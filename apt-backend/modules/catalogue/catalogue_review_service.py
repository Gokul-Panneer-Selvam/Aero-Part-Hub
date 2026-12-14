"""Customer product reviews: upload photos/videos, then post the review (verified purchase only)."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from clients.storage_client import get_storage
from config import AppConfig
from modules.catalogue import catalogue_repo as q
from modules.catalogue.catalogue_exceptions import ReviewAlreadyPosted, ReviewMediaNotUploaded, ReviewMediaUnsupported, ReviewNotAllowed, TooManyReviewMedia, TooManyReviewUploads
from schemas.auth_schema import Customer
from schemas.catalogue_schema import Product, Review, ReviewMedia
from schemas.commerce_schema import Order, OrderLine
from utils.exceptions import FileTooLarge, ProductNotFound
from utils.id_util import new_id

MAX_UNATTACHED = 10
IMAGE_EXT = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
VIDEO_EXT = {"video/mp4": "mp4", "video/quicktime": "mov", "video/webm": "webm"}


def sniff_media(data: bytes) -> tuple[str, str] | None:
    """(kind, content_type) from the file's own signature, never from the client's claim."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image", "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image", "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image", "image/webp"
    if data[4:8] == b"ftyp":
        return "video", "video/quicktime" if data[8:10] == b"qt" else "video/mp4"
    if data.startswith(b"\x1a\x45\xdf\xa3"):
        return "video", "video/webm"
    return None


def media_out(row: ReviewMedia) -> dict:
    return {"id": row.id, "kind": row.kind, "contentType": row.content_type, "url": get_storage().public_url(row.storage_key)}


class ReviewService:
    def __init__(self, session: Session) -> None:
        self.s = session

    def upload_media(self, customer_id: str, data: bytes) -> ReviewMedia:
        cfg = AppConfig.get()
        sniffed = sniff_media(data)
        if sniffed is None:
            raise ReviewMediaUnsupported()
        kind, content_type = sniffed
        limit = cfg.review_image_max_bytes if kind == "image" else cfg.review_video_max_bytes
        if len(data) > limit:
            raise FileTooLarge(f"{'Photos' if kind == 'image' else 'Videos'} can be up to {limit // (1024 * 1024)} MB.")
        waiting = q.count_unattached_media(self.s, customer_id)
        if waiting >= MAX_UNATTACHED:
            raise TooManyReviewUploads()
        media_id = new_id("reviewmedia")
        ext = (IMAGE_EXT | VIDEO_EXT)[content_type]
        key = f"reviews/{customer_id}/{media_id}.{ext}"
        get_storage().put(key, data, content_type, private=False)
        row = ReviewMedia(id=media_id, customer_id=customer_id, kind=kind, content_type=content_type, size_bytes=len(data), storage_key=key)
        return q.save_row(self.s, row)

    def _purchase_line(self, customer_id: str, product_id: str) -> OrderLine:
        """A delivered, not-yet-reviewed order line of this product, oldest first."""
        lines = q.delivered_lines(self.s, customer_id, product_id)
        if not lines:
            raise ReviewNotAllowed()
        reviewed = q.reviewed_line_ids(self.s, customer_id, product_id)
        for line in lines:
            if line.id not in reviewed:
                return line
        raise ReviewAlreadyPosted()

    def post(self, customer_id: str, product_key: str, *, rating: int, title: str, body: str, media_ids: list[str]) -> dict:
        row = q.fetch_row(self.s, product_key, public=True)
        if not row:
            raise ProductNotFound()
        line = self._purchase_line(customer_id, row["id"])
        ids = list(dict.fromkeys(media_ids))
        max_media = AppConfig.get().review_max_media
        if len(ids) > max_media:
            raise TooManyReviewMedia(f"Attach up to {max_media} photos or videos.")
        media: list[ReviewMedia] = []
        if ids:
            media = q.unattached_media(self.s, customer_id, ids)
            if len(media) != len(ids):
                raise ReviewMediaNotUploaded()
            if sum(1 for m in media if m.kind == "video") > 1:
                raise TooManyReviewMedia("Attach at most one video.")
        customer = q.get_row(self.s, Customer, customer_id)
        now = datetime.now(timezone.utc)
        review = Review(id=new_id("review"), product_id=row["id"], customer_id=customer_id, order_line_id=line.id, author_name=customer.full_name if customer else "Customer",
                        rating=rating, title=title.strip(), body=body.strip(), verified_purchase=True, status="published", published_at=now)
        q.save_row(self.s, review)
        for m in media:
            m.review_id = review.id
        self._refresh_rating(row["id"])
        self.s.flush()
        return {"id": review.id, "rating": rating, "title": review.title, "body": review.body, "verifiedPurchase": True, "status": review.status, "media": [media_out(m) for m in media]}

    def _refresh_rating(self, product_id: str) -> None:
        avg, n = q.rating_stats(self.s, product_id)
        product = q.get_row(self.s, Product, product_id)
        product.rating_avg, product.rating_count = avg or 0, n
