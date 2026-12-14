"""Errors of the marketing package. Raise these; `utils/exception_handlers.py` turns them into the response envelope."""
from __future__ import annotations

from utils.exceptions import ConflictError, NotFoundError, UnprocessableError


class AbandonedCartNotFound(NotFoundError):
    code = 'ABANDONED_CART_NOT_FOUND'
    message = 'Abandoned cart not found.'

class BelowCost(UnprocessableError):
    code = 'BELOW_COST'
    message = 'This discount sells the product below cost. Confirm with force=true to proceed.'

class CartEmpty(ConflictError):
    code = 'CART_EMPTY'
    message = 'This cart no longer has any available items.'

class CodeLocked(ConflictError):
    code = 'CODE_LOCKED'
    message = 'A coupon that has been used keeps its code. Create a new coupon instead.'

class CouponExists(ConflictError):
    code = 'COUPON_EXISTS'
    message = 'A coupon with this code already exists.'

class CustomerOptedOut(UnprocessableError):
    code = 'CUSTOMER_OPTED_OUT'
    message = 'This customer has opted out of promotional email, so no offer can be sent.'

class DealInUse(ConflictError):
    code = 'DEAL_IN_USE'
    message = 'A deal that has started cannot be deleted. Deactivate it instead.'

class InvalidDiscount(UnprocessableError):
    code = 'INVALID_DISCOUNT'
    message = 'A percentage offer must be above 0 and below 100.'

class InvalidWindow(UnprocessableError):
    code = 'INVALID_WINDOW'
    message = 'The end time must be after the start time.'

class NotOfferable(ConflictError):
    code = 'NOT_OFFERABLE'

class NothingToRetry(ConflictError):
    code = 'NOTHING_TO_RETRY'
    message = 'There is no failed offer to retry.'

class OfferExists(ConflictError):
    code = 'OFFER_EXISTS'
    message = 'An active offer was already sent for this cart.'

class PlacementTaken(ConflictError):
    code = 'PLACEMENT_TAKEN'
    message = "Another active Today's Deal overlaps this time window."

class ProductNotOnSale(UnprocessableError):
    code = 'PRODUCT_NOT_ON_SALE'
    message = 'Deals can only be set on products that are on sale.'


CONSTRAINT_ERRORS = {"uq_coupons_code": (CouponExists, "code")}
