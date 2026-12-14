"""Product reviews with photo/video attachments: verified purchase only, files sniffed, listed publicly."""
from helpers import API, uid
from test_orders import customer, delivered_order, new_order

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64
MP4 = b"\x00\x00\x00\x18ftypmp42" + b"0" * 64


def upload(client, h, data, ctype="application/octet-stream"):
    return client.post(f"{API}/me/review-media", content=data, headers={**h, "Content-Type": ctype})


def post(client, h, product_id, **over):
    body = {"rating": 5, "title": "Great", "body": "Works exactly as described, well packed.", "mediaIds": [], **over}
    return client.post(f"{API}/products/{product_id}/reviews", json=body, headers=h)


def test_review_needs_a_delivered_purchase(client, admin):
    _, h, _, products = new_order(client, admin)  # placed, not delivered
    assert post(client, h, products[0]["id"]).json()["error"]["code"] == "REVIEW_NOT_ALLOWED"
    _, other, _ = customer(client)
    assert post(client, other, products[0]["id"]).json()["error"]["code"] == "REVIEW_NOT_ALLOWED"
    assert client.post(f"{API}/products/{products[0]['id']}/reviews", json={"rating": 5, "body": "Nice product indeed."}).status_code == 401


def test_review_with_photo_and_video_is_listed_with_media(client, admin):
    _, h, _, products = delivered_order(client, admin)
    pid = products[0]["id"]
    img = upload(client, h, PNG)
    vid = upload(client, h, MP4)
    assert img.status_code == 201 and img.json()["data"]["kind"] == "image" and vid.json()["data"]["kind"] == "video"
    r = post(client, h, pid, mediaIds=[img.json()["data"]["id"], vid.json()["data"]["id"]])
    assert r.status_code == 201, r.text
    assert [m["kind"] for m in r.json()["data"]["media"]] == ["image", "video"]
    listing = client.get(f"{API}/products/{pid}/reviews").json()["data"]
    assert len(listing) == 1 and [m["kind"] for m in listing[0]["media"]] == ["image", "video"] and listing[0]["media"][0]["url"].startswith("http")
    assert listing[0]["verifiedPurchase"] is True
    # one review per purchase; the attachments are used up
    assert post(client, h, pid).json()["error"]["code"] == "REVIEW_ALREADY_POSTED"


def test_review_attachment_rules(client, admin):
    _, h, _, products = delivered_order(client, admin)
    pid = products[0]["id"]
    assert upload(client, h, b"not an image or video at all").json()["error"]["code"] == "UNSUPPORTED_FILE"
    assert upload(client, h, b"\xff\xd8\xff" + b"0" * (5 * 1024 * 1024 + 10)).status_code == 413
    assert post(client, h, pid, mediaIds=["rvm_missing"]).json()["error"]["code"] == "REVIEW_MEDIA_NOT_FOUND"
    two_videos = [upload(client, h, MP4).json()["data"]["id"] for _ in range(2)]
    assert post(client, h, pid, mediaIds=two_videos).json()["error"]["code"] == "TOO_MANY_FILES"
    # someone else's upload cannot be attached
    _, other, _ = customer(client)
    theirs = upload(client, other, PNG).json()["data"]["id"]
    assert post(client, h, pid, mediaIds=[theirs]).json()["error"]["code"] == "REVIEW_MEDIA_NOT_FOUND"
    assert post(client, h, pid, rating=6).status_code == 422
