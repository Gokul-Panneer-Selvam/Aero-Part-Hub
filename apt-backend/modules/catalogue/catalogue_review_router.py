"""Customer review routes: attach photos/videos, post a review of a delivered product."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from clients.db_client import UnitOfWork, get_uow
from config import AppConfig
from modules.catalogue.catalogue_dto import PostReviewIn, PostReviewOut, UploadReviewMediaOut
from modules.catalogue.catalogue_review_service import ReviewService, media_out
from utils.exceptions import FileTooLarge
from utils.ratelimit_util import rate_limit
from utils.route_util import TypedRoute
from utils.security_util import CustomerContext, get_customer

router = APIRouter(route_class=TypedRoute)


def _json(data: Any, status: int = 200) -> JSONResponse:
    resp = JSONResponse(jsonable_encoder(data, by_alias=True), status_code=status)
    resp.headers["Cache-Control"] = "no-store"
    return resp


async def media_body(request: Request) -> bytes:
    """The raw file is the request body; stop reading as soon as it is over the largest allowed size."""
    limit = max(AppConfig.get().review_image_max_bytes, AppConfig.get().review_video_max_bytes)
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > limit:
            raise FileTooLarge(f"Attachments can be up to {limit // (1024 * 1024)} MB.")
    return bytes(data)


@router.post("/me/review-media", tags=["Reviews"], status_code=201, summary="Upload one review photo (JPEG/PNG/WebP) or video (MP4/WebM) as the raw request body",
             dependencies=[Depends(rate_limit("review_media", 30, 600))], response_model=UploadReviewMediaOut)
def upload_review_media(uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer), data: bytes = Depends(media_body)):
    return _json(media_out(ReviewService(uow.session).upload_media(me.id, data)), 201)


@router.post("/products/{id_or_slug}/reviews", tags=["Reviews"], status_code=201, summary="Review a product you have received, optionally with photos or a video",
             dependencies=[Depends(rate_limit("review_post", 10, 3600))], response_model=PostReviewOut)
def post_review(id_or_slug: str, dto: PostReviewIn, uow: UnitOfWork = Depends(get_uow), me: CustomerContext = Depends(get_customer)):
    return _json(ReviewService(uow.session).post(me.id, id_or_slug, rating=dto.rating, title=dto.title, body=dto.body, media_ids=dto.media_ids), 201)
