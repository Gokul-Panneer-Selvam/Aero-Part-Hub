"""Errors of the catalogue package. Raise these; `utils/exception_handlers.py` turns them into the response envelope."""
from __future__ import annotations

from utils.exceptions import BadRequestError, ConflictError, NotFoundError, PreconditionFailedError, PreconditionRequiredError, UnprocessableError


class AlreadyOnSale(ConflictError):
    code = 'ALREADY_ON_SALE'
    message = 'Product is already on sale.'

class BrandExists(ConflictError):
    code = 'BRAND_EXISTS'
    message = 'A brand with this name already exists.'

class BrandInUse(ConflictError):
    code = 'BRAND_IN_USE'
    message = 'This brand has products. Disable it instead.'

class BrandNotFound(UnprocessableError):
    code = 'BRAND_NOT_FOUND'
    message = 'Brand does not exist.'

class BrandRecordNotFound(NotFoundError):
    code = 'BRAND_NOT_FOUND'
    message = 'Brand not found.'

class CategoryExists(ConflictError):
    code = 'CATEGORY_EXISTS'
    message = 'A category with this name already exists here.'

class CategoryNotEmpty(ConflictError):
    code = 'CATEGORY_NOT_EMPTY'
    message = 'Move or delete its subcategories and products first.'

class CategoryNotFound(UnprocessableError):
    code = 'CATEGORY_NOT_FOUND'
    message = 'Category does not exist.'

class CategoryRecordNotFound(NotFoundError):
    code = 'CATEGORY_NOT_FOUND'
    message = 'Category not found.'

class DuplicateSpecKey(UnprocessableError):
    code = 'DUPLICATE_SPEC_KEY'
    message = 'Spec keys must be unique within a category.'

class EmptyFile(UnprocessableError):
    code = 'EMPTY_FILE'
    message = 'The file has no product rows.'

class ImageNotFound(NotFoundError):
    code = 'IMAGE_NOT_FOUND'
    message = 'Image not found on this product.'

class ImageRequired(ConflictError):
    code = 'IMAGE_REQUIRED'
    message = 'A product that is on sale needs at least one image. Stop the sale first.'

class ProductImageMissing(UnprocessableError):
    code = 'IMAGE_REQUIRED'
    message = 'Provide mediaId or url for each image.'

class ImportCommitted(ConflictError):
    code = 'IMPORT_COMMITTED'
    message = 'This import was already committed.'

class ImportNotFound(NotFoundError):
    code = 'IMPORT_NOT_FOUND'
    message = 'Import not found.'

class InvalidAvailability(BadRequestError):
    code = 'INVALID_AVAILABILITY'

class InvalidFile(UnprocessableError):
    code = 'INVALID_FILE'
    message = 'The file is not a ZIP archive.'

class InvalidIfMatch(BadRequestError):
    code = 'INVALID_IF_MATCH'
    message = 'If-Match must be the ETag returned by the resource.'

class InvalidMove(ConflictError):
    code = 'INVALID_MOVE'
    message = 'A category cannot be moved under itself or its own descendants.'

class InvalidOrder(UnprocessableError):
    code = 'INVALID_ORDER'
    message = "orderedMediaIds must contain exactly the product's current images."

class InvalidPrice(UnprocessableError):
    code = 'INVALID_PRICE'
    message = 'MRP cannot be lower than the selling price.'

class InvalidPriceRange(BadRequestError):
    code = 'INVALID_PRICE'
    message = 'minPricePaise cannot exceed maxPricePaise.'

class InvalidProducts(UnprocessableError):
    code = 'INVALID_PRODUCTS'
    message = 'Only products that are on sale can be pinned as popular.'

class InvalidPublication(BadRequestError):
    code = 'INVALID_PUBLICATION'
    message = 'publication must be draft, on_sale or stopped.'

class InvalidRelated(UnprocessableError):
    code = 'INVALID_RELATED'
    message = 'A product cannot be related to itself.'

class InvalidSort(BadRequestError):
    code = 'INVALID_SORT'

class InvalidSpecValue(UnprocessableError):
    code = 'INVALID_SPEC_VALUE'

class MediaNotFound(UnprocessableError):
    code = 'MEDIA_NOT_FOUND'
    message = 'Image not found.'

class MissingColumns(UnprocessableError):
    code = 'MISSING_COLUMNS'

class NotOnSale(ConflictError):
    code = 'NOT_ON_SALE'
    message = 'Only products that are on sale can be stopped.'

class NotReady(UnprocessableError):
    code = 'NOT_READY'
    message = 'Product is missing required information.'

class PreconditionFailed(PreconditionFailedError):
    code = 'PRECONDITION_FAILED'
    message = 'This record was changed by someone else. Reload and try again.'

class PreconditionRequired(PreconditionRequiredError):
    code = 'PRECONDITION_REQUIRED'
    message = "If-Match header with the record's ETag is required."

class ProductInUse(ConflictError):
    code = 'PRODUCT_IN_USE'
    message = 'Only draft products with no history can be deleted. Stop the sale instead.'

class QueryTooShort(BadRequestError):
    code = 'QUERY_TOO_SHORT'
    message = 'Search text must be at least 2 characters.'

class SkuTaken(ConflictError):
    code = 'SKU_TAKEN'
    message = 'A product with this SKU already exists.'

class SpecTypeInUse(ConflictError):
    code = 'SPEC_TYPE_IN_USE'

class TooManyImages(UnprocessableError):
    code = 'TOO_MANY_IMAGES'
    message = 'A product can have at most 5 images.'

class TooManyRows(UnprocessableError):
    code = 'TOO_MANY_ROWS'

class UnknownFilter(BadRequestError):
    code = 'UNKNOWN_FILTER'
    message = 'One or more filters are not valid.'

class UnknownSpec(UnprocessableError):
    code = 'UNKNOWN_SPEC'
    message = 'Some specs are not defined for this category.'

class ZipTooLarge(UnprocessableError):
    code = 'ZIP_TOO_LARGE'
    message = 'The archive holds too much data once unpacked.'


# database constraint name -> (error, field): the app-level handler uses this when a unique index refuses an insert or update
class SlugTaken(ConflictError):
    code = 'SLUG_TAKEN'
    message = 'That URL name is already used. Choose another.'


CONSTRAINT_ERRORS = {
    "uq_brands_lower_name": (BrandExists, "name"),
    "uq_categories_parent_name": (CategoryExists, "name"),
    "uq_products_sku": (SkuTaken, "sku"),
    "uq_products_slug": (SlugTaken, "slug"),
    "uq_brands_slug": (SlugTaken, "slug"),
    "uq_categories_slug": (SlugTaken, "slug"),
    "uq_spec_fields_category_key": (DuplicateSpecKey, "key"),
}

class ReviewAlreadyPosted(ConflictError):
    code = 'REVIEW_ALREADY_POSTED'
    message = 'You have already reviewed this purchase.'

class ReviewMediaNotUploaded(UnprocessableError):
    code = 'REVIEW_MEDIA_NOT_FOUND'
    message = 'One of the attachments could not be found. Upload it again.'

class ReviewMediaUnsupported(UnprocessableError):
    code = 'UNSUPPORTED_FILE'
    message = 'Attach a JPEG, PNG or WebP photo, or an MP4 or WebM video.'

class ReviewNotAllowed(UnprocessableError):
    code = 'REVIEW_NOT_ALLOWED'
    message = 'You can review a product once it has been delivered to you.'

class TooManyReviewMedia(UnprocessableError):
    code = 'TOO_MANY_FILES'

class TooManyReviewUploads(ConflictError):
    code = 'TOO_MANY_UPLOADS'
    message = 'You have too many attachments waiting to be posted with a review.'
