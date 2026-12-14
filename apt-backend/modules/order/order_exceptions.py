"""Errors of the order package. Raise these; `utils/exception_handlers.py` turns them into the response envelope."""
from __future__ import annotations

from utils.exceptions import ConflictError, NotFoundError, UnprocessableError


class AwbInUse(ConflictError):
    code = 'AWB_IN_USE'
    message = 'This tracking number is already attached to a shipment.'

class AwbRequired(UnprocessableError):
    code = 'AWB_REQUIRED'
    message = 'No courier integration is configured: enter the courier and tracking number.'

class CarrierTrackingUnavailable(ConflictError):
    code = 'CARRIER_TRACKING_UNAVAILABLE'
    message = 'Tracking for this shipment is entered by hand; there is no courier feed to refresh.'

class EvidenceNotFound(NotFoundError):
    code = 'EVIDENCE_NOT_FOUND'
    message = 'Photo not found.'

class EvidenceNotUploaded(UnprocessableError):
    code = 'EVIDENCE_NOT_FOUND'
    message = 'One of the photos could not be found. Upload it again.'

class EvidenceRequired(UnprocessableError):
    code = 'EVIDENCE_REQUIRED'
    message = 'Add at least one photo showing the problem.'

class InvalidEventTime(UnprocessableError):
    code = 'INVALID_EVENT_TIME'
    message = 'The event time needs a time zone and cannot be in the future.'

class InvalidTransition(ConflictError):
    code = 'INVALID_TRANSITION'
    message = 'A pickup can be arranged only for an approved request.'

class InvoiceNotAllowed(ConflictError):
    code = 'INVOICE_NOT_ALLOWED'
    message = 'Start processing the order before issuing its invoice.'

class InvoiceNotIssued(NotFoundError):
    code = 'INVOICE_NOT_ISSUED'
    message = 'The invoice for this order has not been issued yet.'

class LabelNotAvailable(NotFoundError):
    code = 'LABEL_NOT_AVAILABLE'
    message = 'This shipment has no courier label.'

class NoShipment(ConflictError):
    code = 'NO_SHIPMENT'
    message = 'This order has no shipment yet.'

class NotDelivered(UnprocessableError):
    code = 'NOT_DELIVERED'
    message = 'A replacement can be requested only after the order is delivered.'

class NotReorderable(ConflictError):
    code = 'NOT_REORDERABLE'
    message = 'Replacement orders cannot be reordered. Reorder the original order instead.'

class OrderLineNotFound(NotFoundError):
    code = 'ORDER_LINE_NOT_FOUND'
    message = 'That item is not part of this order.'

class OrderNotCancellable(ConflictError):
    code = 'ORDER_NOT_CANCELLABLE'
    message = 'This order can no longer be cancelled online. Please contact support.'

class OrderNotFound(NotFoundError):
    code = 'ORDER_NOT_FOUND'
    message = 'Order not found.'

class OutsideReplacementWindow(UnprocessableError):
    code = 'OUTSIDE_REPLACEMENT_WINDOW'
    message = 'The replacement window for this item has closed.'

class PaymentRequired(ConflictError):
    code = 'PAYMENT_REQUIRED'
    message = 'This order has not been paid, so it cannot start processing.'

class PickupExists(ConflictError):
    code = 'PICKUP_EXISTS'
    message = 'A pickup is already recorded for this request.'

class QuantityExceeded(UnprocessableError):
    code = 'QUANTITY_EXCEEDED'

class ReplacementExists(ConflictError):
    code = 'REPLACEMENT_EXISTS'
    message = 'There is already an open replacement request for this item.'

class ReplacementNotFound(NotFoundError):
    code = 'REPLACEMENT_NOT_FOUND'
    message = 'Replacement request not found.'

class ShipmentNotFound(NotFoundError):
    code = 'SHIPMENT_NOT_FOUND'
    message = 'Shipment not found.'

class TooManyFiles(UnprocessableError):
    code = 'TOO_MANY_FILES'

class TooManyUploads(ConflictError):
    code = 'TOO_MANY_UPLOADS'
    message = 'You have too many photos waiting to be attached to a request.'

class UnsupportedFile(UnprocessableError):
    code = 'UNSUPPORTED_FILE'
    message = 'Upload a JPEG, PNG or WebP photo.'

class UseDedicatedAction(ConflictError):
    code = 'USE_DEDICATED_ACTION'
    message = 'Create a shipment to ship an order, or use the cancel action to cancel it.'


CONSTRAINT_ERRORS = {"uq_replacements_one_open_per_line": (ReplacementExists, "orderLineId")}
