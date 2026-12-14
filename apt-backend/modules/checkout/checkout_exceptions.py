"""Errors of the checkout package. Raise these; `utils/exception_handlers.py` turns them into the response envelope."""
from __future__ import annotations

from utils.exceptions import BadRequestError, ConflictError, NotFoundError, UnprocessableError


class AddressNotFound(UnprocessableError):
    code = 'ADDRESS_NOT_FOUND'
    message = 'Choose one of your saved addresses.'

class AddressNotServiceable(UnprocessableError):
    code = 'ADDRESS_NOT_SERVICEABLE'
    message = 'We cannot deliver to this PIN code yet.'

class CartChanged(ConflictError):
    code = 'CART_CHANGED'
    message = 'Some items in your cart changed. Review your cart and try again.'

class CartEmpty(UnprocessableError):
    code = 'CART_EMPTY'
    message = 'Your cart is empty.'

class CartLineNotFound(NotFoundError):
    code = 'CART_LINE_NOT_FOUND'
    message = 'Cart line not found.'

class CartNotFound(NotFoundError):
    code = 'CART_NOT_FOUND'
    message = 'You do not have a cart yet.'

class IdempotencyConflict(ConflictError):
    code = 'IDEMPOTENCY_CONFLICT'
    message = 'This Idempotency-Key was already used for a different request.'

class ItemsUnavailable(ConflictError):
    code = 'ITEMS_UNAVAILABLE'
    message = 'Some items cannot be ordered right now.'

class OfferApplied(ConflictError):
    code = 'OFFER_APPLIED'
    message = 'A special offer is already applied to this cart. Remove it to use a coupon.'

class OfferInvalid(BadRequestError):
    code = 'OFFER_INVALID'
    message = 'This link or token is not valid.'

class OfferNotAvailable(ConflictError):
    code = 'OFFER_NOT_AVAILABLE'
    message = 'This offer can no longer be applied to your cart.'

class OutOfStock(ConflictError):
    code = 'OUT_OF_STOCK'
    message = 'This item is out of stock.'

class PreviewStale(ConflictError):
    code = 'PREVIEW_STALE'
    message = 'Your cart changed. Review your order again.'

class PriceChanged(ConflictError):
    code = 'PRICE_CHANGED'
    message = 'Prices changed since you reviewed your order. Review it again.'


class CouponInvalid(UnprocessableError):
    code = "COUPON_INVALID"
    message = "This coupon code is not valid."


class CouponNotStarted(UnprocessableError):
    code = "COUPON_NOT_STARTED"
    message = "This coupon is not valid yet."


class CouponExpired(UnprocessableError):
    code = "COUPON_EXPIRED"
    message = "This coupon has expired."


class CouponMinOrder(UnprocessableError):
    code = "COUPON_MIN_ORDER"
    message = "Add more items to use this coupon."


class CouponLimitReached(UnprocessableError):
    code = "COUPON_LIMIT_REACHED"
    message = "This coupon has been fully redeemed."


class CouponNotEligible(UnprocessableError):
    code = "COUPON_NOT_ELIGIBLE"
    message = "This coupon does not apply to the items in your cart."


class PreviewExpired(ConflictError):
    code = "PREVIEW_EXPIRED"
    message = "Your order summary has expired. Review it again."


class PreviewInvalid(BadRequestError):
    code = "PREVIEW_INVALID"
    message = "This link or token is not valid."


class OfferExpired(ConflictError):
    code = "OFFER_EXPIRED"
    message = "This offer has expired."
