"""Catalogue, deal and storefront request/response models."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import Field, field_validator

from dto.base_dto import CamelModel, StrictModel


class MediaRefOut(CamelModel):
    id: str
    url: str
    alt: str = ""
    is_primary: bool = False
    sort_order: int = 0


class ActiveDealOut(CamelModel):
    deal_id: str
    name: str
    ends_at: datetime


class PriceOut(CamelModel):
    selling_paise: int
    mrp_paise: int | None = None
    discount_percent: int | None = None
    tax_inclusive: bool = True
    gst_rate_percent: float | None = None
    active_deal: ActiveDealOut | None = None


class AvailabilityOut(CamelModel):
    state: Literal["in_stock", "low_stock", "out_of_stock", "pre_order"]
    available: int
    expected_available_on: date | None = None


class SpecValueOut(CamelModel):
    key: str
    label: str
    value: str
    numeric: float | None = None
    unit: str | None = None


class RatingOut(CamelModel):
    average: float
    count: int


class BrandRefOut(CamelModel):
    id: str
    name: str


class CategoryRefOut(CamelModel):
    id: str
    name: str
    slug: str
    path: list[str]


class ProductSummaryOut(CamelModel):
    id: str
    slug: str
    sku: str
    name: str
    brand: BrandRefOut
    category: CategoryRefOut
    primary_image: MediaRefOut | None = None
    price: PriceOut
    rating: RatingOut
    availability: AvailabilityOut
    badges: list[Literal["best_seller", "pre_order", "deal", "new"]] = Field(default_factory=list, max_length=1)
    spec_highlights: list[SpecValueOut] = Field(default_factory=list)


class TaxBreakdownOut(CamelModel):
    base_paise: int
    gst_total_paise: int
    intra_state: dict[str, int]
    inter_state: dict[str, int]


class DgcaOut(CamelModel):
    applies: bool = False
    prominent: bool = False
    notes: str = ""
    source: Literal["product", "default"] | None = None


class ProductDetailOut(ProductSummaryOut):
    description: str = ""
    use_case: str = ""
    model_number: str = ""
    mpn: str = ""
    images: list[MediaRefOut] = Field(default_factory=list)
    specs: list[SpecValueOut] = Field(default_factory=list)
    compliance_notes: str = ""
    dgca: DgcaOut = Field(default_factory=DgcaOut)
    hsn: str | None = None
    replacement_window_days: int = 7
    tax_breakdown: TaxBreakdownOut | None = None
    related_product_ids: list[str] = Field(default_factory=list)
    canonical_url: str


class ProductAdminOut(ProductDetailOut):
    publication: Literal["draft", "on_sale", "stopped"]
    cost_paise: int | None = None
    weight_grams: int | None = None
    length_cm: int | None = None
    width_cm: int | None = None
    height_cm: int | None = None
    best_seller: bool
    pre_order: bool
    pre_order_expected_on: date | None = None
    inventory: dict[str, int]
    readiness: dict[str, Any]
    needs_review: bool = False
    version: int
    updated_at: datetime


class SpecFieldOut(CamelModel):
    id: str | None = None
    key: str
    label: str
    type: Literal["numeric", "enum", "text"]
    unit: str | None = None
    required: bool = False
    filterable: bool = False
    sort_order: int = 0


class CategoryOut(CamelModel):
    id: str
    name: str
    slug: str
    description: str = ""
    image: MediaRefOut | None = None
    sort_order: int = 0
    enabled: bool = True
    show_on_home: bool = False
    parent_id: str | None = None
    children: list["CategoryOut"] = Field(default_factory=list)
    spec_fields: list[SpecFieldOut] = Field(default_factory=list)
    product_count: int | None = None
    version: int | None = None


class BrandOut(CamelModel):
    id: str
    name: str
    slug: str
    enabled: bool = True
    product_count: int = 0
    updated_at: datetime | None = None
    version: int | None = None


class ReviewMediaOut(CamelModel):
    id: str
    kind: Literal["image", "video"]
    content_type: str
    url: str


class UploadReviewMediaOut(ReviewMediaOut):
    pass


class PostReviewIn(StrictModel):
    rating: int = Field(ge=1, le=5)
    title: str = Field(default="", max_length=120)
    body: str = Field(min_length=10, max_length=2000)
    media_ids: list[str] = Field(default_factory=list, max_length=5)


class PostReviewOut(CamelModel):
    id: str
    rating: int
    title: str
    body: str
    verified_purchase: bool
    status: str
    media: list[ReviewMediaOut] = Field(default_factory=list)


class ReviewOut(CamelModel):
    id: str
    author: dict[str, str]
    rating: int
    title: str = ""
    body: str = ""
    verified_purchase: bool = True
    created_at: datetime
    media: list[ReviewMediaOut] = Field(default_factory=list)


class DealPublicOut(CamelModel):
    id: str
    name: str
    placement: str
    discount_type: str
    value: float
    ends_at: datetime


class DealOut(CamelModel):
    id: str
    name: str
    placement: Literal["todays_deal", "week_deal", "other"]
    product_id: str
    sku: str | None = None
    product_name: str | None = None
    discount_type: Literal["percentage", "amount"]
    value: float
    starts_at: datetime
    ends_at: datetime
    state: Literal["scheduled", "active", "expired", "inactive"]
    active: bool
    version: int


# ───────────── admin inputs ─────────────
class SpecFieldIn(StrictModel):
    key: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9_]+$")
    label: str = Field(min_length=1, max_length=80)
    type: Literal["numeric", "enum", "text"] = "text"
    unit: str | None = Field(default=None, max_length=20)
    required: bool = False
    filterable: bool = False
    sort_order: int = 0

    @field_validator("filterable")
    @classmethod
    def _text_not_filterable(cls, v: bool, info):
        if v and info.data.get("type") == "text":
            raise ValueError("text spec fields cannot be filterable; use numeric or enum")
        return v


class CategoryCreate(StrictModel):
    name: str = Field(min_length=1, max_length=80)
    parent_id: str | None = None
    image_url: str | None = None
    sort_order: int | None = None
    show_on_home: bool = False
    description: str = Field(default="", max_length=500)


class CategoryUpdate(StrictModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    parent_id: str | None = Field(default=None)
    image_url: str | None = None
    enabled: bool | None = None
    show_on_home: bool | None = None
    description: str | None = Field(default=None, max_length=500)


class CategoryOrderIn(StrictModel):
    parent_id: str | None = None
    ordered_ids: list[str] = Field(min_length=1)


class BrandCreate(StrictModel):
    name: str = Field(min_length=1, max_length=80)


class BrandUpdate(StrictModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    enabled: bool | None = None


class ProductImageIn(StrictModel):
    media_id: str | None = None
    url: str | None = None
    alt: str = ""
    is_primary: bool = False


class ProductCreate(StrictModel):
    name: str = Field(min_length=2, max_length=200)
    sku: str = Field(min_length=2, max_length=64, pattern=r"^[A-Za-z0-9._\-]+$")
    brand_id: str
    category_id: str
    model_number: str = ""
    mpn: str = ""
    description: str = ""
    use_case: str = ""
    specs: dict[str, str] = Field(default_factory=dict)
    selling_paise: int = Field(ge=0)
    mrp_paise: int | None = Field(default=None, ge=0)
    cost_paise: int | None = Field(default=None, ge=0)
    gst_rate_percent: float | None = Field(default=None, ge=0, le=100)
    hsn: str | None = None
    replacement_window_days: int = Field(default=7, ge=0, le=60)
    weight_grams: int | None = Field(default=None, ge=1, le=100000)
    length_cm: int | None = Field(default=None, ge=1, le=300)
    width_cm: int | None = Field(default=None, ge=1, le=300)
    height_cm: int | None = Field(default=None, ge=1, le=300)
    best_seller: bool = False
    pre_order: bool = False
    pre_order_expected_on: date | None = None
    compliance_notes: str = ""
    related_product_ids: list[str] = Field(default_factory=list, max_length=8)
    images: list[ProductImageIn] = Field(default_factory=list, max_length=5)
    opening_stock: int = Field(default=0, ge=0)
    stock_threshold: int = Field(default=0, ge=0)


class ProductUpdate(StrictModel):
    """Partial update. Stock is never edited here (inventory ledger only)."""

    name: str | None = Field(default=None, min_length=2, max_length=200)
    sku: str | None = Field(default=None, min_length=2, max_length=64, pattern=r"^[A-Za-z0-9._\-]+$")
    brand_id: str | None = None
    category_id: str | None = None
    model_number: str | None = None
    mpn: str | None = None
    description: str | None = None
    use_case: str | None = None
    specs: dict[str, str] | None = None
    selling_paise: int | None = Field(default=None, ge=0)
    mrp_paise: int | None = Field(default=None, ge=0)
    cost_paise: int | None = Field(default=None, ge=0)
    gst_rate_percent: float | None = Field(default=None, ge=0, le=100)
    hsn: str | None = None
    replacement_window_days: int | None = Field(default=None, ge=0, le=60)
    weight_grams: int | None = Field(default=None, ge=1, le=100000)
    length_cm: int | None = Field(default=None, ge=1, le=300)
    width_cm: int | None = Field(default=None, ge=1, le=300)
    height_cm: int | None = Field(default=None, ge=1, le=300)
    best_seller: bool | None = None
    pre_order: bool | None = None
    pre_order_expected_on: date | None = None
    compliance_notes: str | None = None


class RelatedProductsIn(StrictModel):
    product_ids: list[str] = Field(max_length=8)


class ImageOrderIn(StrictModel):
    ordered_media_ids: list[str] = Field(min_length=1)


class DealIn(StrictModel):
    name: str = Field(min_length=2, max_length=120)
    placement: Literal["todays_deal", "week_deal", "other"]
    product_id: str
    discount_type: Literal["percentage", "amount"]
    value: float = Field(gt=0)
    starts_at: datetime
    ends_at: datetime
    force: bool = False


class DealUpdate(StrictModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    placement: Literal["todays_deal", "week_deal", "other"] | None = None
    product_id: str | None = None
    discount_type: Literal["percentage", "amount"] | None = None
    value: float | None = Field(default=None, gt=0)
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    force: bool = False


class PopularOrderIn(StrictModel):
    ordered_product_ids: list[str] = Field(max_length=24)


class StorefrontDraftIn(StrictModel):
    content: Any


# ───────────── generated response models ─────────────
class ActivateDealOut(CamelModel):
    id: str
    name: str
    placement: str
    product_id: str
    sku: str
    product_name: str
    discount_type: str
    value: float
    starts_at: str
    ends_at: str
    state: str
    active: bool
    version: int


class ApplyDraftOut(CamelModel):
    active_version: int
    type: str


class CreateBrandOut(CamelModel):
    id: str
    name: str
    slug: str
    enabled: bool
    product_count: int
    updated_at: str
    version: int


class CreateCategoryOut(CamelModel):
    id: str
    name: str
    slug: str
    description: str = ""
    image: Any = None
    sort_order: int
    enabled: bool
    show_on_home: bool
    parent_id: str | None = None
    children: list[Any]
    spec_fields: list[Any]
    product_count: int
    version: int


class CreateDealOut(CamelModel):
    id: str
    name: str
    placement: str
    product_id: str
    sku: str
    product_name: str
    discount_type: str
    value: float
    starts_at: str
    ends_at: str
    state: str
    active: bool
    version: int


class DeactivateDealOut(CamelModel):
    id: str
    name: str
    placement: str
    product_id: str
    sku: str
    product_name: str
    discount_type: str
    value: float
    starts_at: str
    ends_at: str
    state: str
    active: bool
    version: int


class GetDraftOut(CamelModel):
    type: str
    version: int
    content: Any
    edited_by: str
    updated_at: str
    active_version: int | None = None
    differs_from_active: bool


class ListBrandsOut(CamelModel):
    data: list[ListBrandsOutDataItem]


class ListBrandsOutDataItem(CamelModel):
    id: str
    name: str
    slug: str
    enabled: bool
    product_count: int
    updated_at: str
    version: int


class ListCategoriesOut(CamelModel):
    data: list[ListCategoriesOutDataItem]


class ListCategoriesOutDataItem(CamelModel):
    id: str
    name: str
    slug: str
    description: str = ""
    image: ListCategoriesOutDataItemImage | None = None
    sort_order: int
    enabled: bool
    show_on_home: bool
    parent_id: Any = None
    children: list[ListCategoriesOutDataItemChildrenItem]
    spec_fields: list[ListCategoriesOutDataItemSpecFieldsItem]
    product_count: int
    version: int


class ListCategoriesOutDataItemImage(CamelModel):
    id: str
    url: str
    alt: str
    is_primary: bool
    sort_order: int


class ListCategoriesOutDataItemChildrenItem(CamelModel):
    id: str
    name: str
    slug: str
    description: str = ""
    image: Any = None
    sort_order: int
    enabled: bool
    show_on_home: bool
    parent_id: str
    children: list[ListCategoriesOutDataItemChildrenItemChildrenItem]
    spec_fields: list[Any]
    product_count: int
    version: int


class ListCategoriesOutDataItemChildrenItemChildrenItem(CamelModel):
    id: str
    name: str
    slug: str
    description: str = ""
    image: Any = None
    sort_order: int
    enabled: bool
    show_on_home: bool
    parent_id: str
    children: list[Any]
    spec_fields: list[Any]
    product_count: int
    version: int


class ListCategoriesOutDataItemSpecFieldsItem(CamelModel):
    id: str
    key: str
    label: str
    type: str
    unit: str | None = None
    required: bool
    filterable: bool
    sort_order: int


class ListDealsOut(CamelModel):
    data: list[ListDealsOutDataItem]


class ListDealsOutDataItem(CamelModel):
    id: str
    name: str
    placement: str
    product_id: str
    sku: str
    product_name: str
    discount_type: str
    value: float
    starts_at: str
    ends_at: str
    state: str
    active: bool
    version: int


class ListProductsOut(CamelModel):
    data: list[dict[str, Any]]
    page: ListProductsOutPage


class ListProductsOutPage(CamelModel):
    limit: int
    next_cursor: str | None = None
    has_more: bool
    total: int
    total_is_estimate: bool


class RequestApplyOut(CamelModel):
    challenge: RequestApplyOutChallenge
    draft_version: int


class RequestApplyOutChallenge(CamelModel):
    challenge_id: str
    channel: str
    masked_recipient: str
    expires_at: str
    resend_available_at: str


class SaveDraftOut(CamelModel):
    type: str
    version: int
    content: Any
    edited_by: str
    updated_at: str
    active_version: int | None = None
    differs_from_active: bool


class SetPopularOut(CamelModel):
    ordered_product_ids: list[str]


class SetSpecFieldsOut(CamelModel):
    id: str
    name: str
    slug: str
    description: str = ""
    image: Any = None
    sort_order: int
    enabled: bool
    show_on_home: bool
    parent_id: Any = None
    children: list[Any]
    spec_fields: list[SetSpecFieldsOutSpecFieldsItem]
    product_count: int
    version: int


class SetSpecFieldsOutSpecFieldsItem(CamelModel):
    id: str
    key: str
    label: str
    type: str
    unit: str | None = None
    required: bool
    filterable: bool
    sort_order: int


class StorefrontVersionsOut(CamelModel):
    data: list[StorefrontVersionsOutDataItem]


class StorefrontVersionsOutDataItem(CamelModel):
    version: int
    state: str
    applied_by: str
    applied_at: str
    updated_at: str


class UpdateBrandOut(CamelModel):
    id: str
    name: str
    slug: str
    enabled: bool
    product_count: int
    updated_at: str
    version: int


class UpdateCategoryOut(CamelModel):
    id: str
    name: str
    slug: str
    description: str = ""
    image: UpdateCategoryOutImage | None = None
    sort_order: int
    enabled: bool
    show_on_home: bool
    parent_id: str | None = None
    children: list[UpdateCategoryOutChildrenItem]
    spec_fields: list[UpdateCategoryOutSpecFieldsItem]
    product_count: int
    version: int


class UpdateCategoryOutImage(CamelModel):
    id: str
    url: str
    alt: str
    is_primary: bool
    sort_order: int


class UpdateCategoryOutChildrenItem(CamelModel):
    id: str
    name: str
    slug: str
    description: str = ""
    image: Any = None
    sort_order: int
    enabled: bool
    show_on_home: bool
    parent_id: str
    children: list[Any]
    spec_fields: list[Any]
    product_count: int
    version: int


class UpdateCategoryOutSpecFieldsItem(CamelModel):
    id: str
    key: str
    label: str
    type: str
    unit: str | None = None
    required: bool
    filterable: bool
    sort_order: int


class UpdateDealOut(CamelModel):
    id: str
    name: str
    placement: str
    product_id: str
    sku: str
    product_name: str
    discount_type: str
    value: float
    starts_at: str
    ends_at: str
    state: str
    active: bool
    version: int


class CommitOut(CamelModel):
    import_id: str
    status: str
    counts: CommitOutCounts
    rows: list[CommitOutRowsItem]
    warnings: list[CommitOutWarningsItem]
    images_uploaded: int
    created_at: str
    result: CommitOutResult


class CommitOutCounts(CamelModel):
    rows: int
    valid: int
    invalid: int


class CommitOutRowsItem(CamelModel):
    line: int
    sku: str
    name: str
    status: str
    errors: list[CommitOutRowsItemErrorsItem]
    image_names: list[str]


class CommitOutRowsItemErrorsItem(CamelModel):
    field: str
    message: str


class CommitOutWarningsItem(CamelModel):
    sku: str
    file: str
    line: int
    type: str


class CommitOutResult(CamelModel):
    created: int
    failed: int
    skipped: int
    rows: list[CommitOutResultRowsItem]


class CommitOutResultRowsItem(CamelModel):
    line: int
    sku: str
    name: str
    status: str
    product_id: str | None = None
    errors: list[CommitOutResultRowsItemErrorsItem] | None = None


class CommitOutResultRowsItemErrorsItem(CamelModel):
    field: str
    message: str


class GetImportOut(CamelModel):
    import_id: str
    status: str
    counts: GetImportOutCounts
    rows: list[GetImportOutRowsItem]
    warnings: list[Any]
    images_uploaded: int
    created_at: str


class GetImportOutCounts(CamelModel):
    rows: int
    valid: int
    invalid: int


class GetImportOutRowsItem(CamelModel):
    line: int
    sku: str
    name: str
    status: str
    errors: list[GetImportOutRowsItemErrorsItem]
    image_names: list[str]


class GetImportOutRowsItemErrorsItem(CamelModel):
    field: str
    message: str


class ImagesOut(CamelModel):
    import_id: str
    status: str
    counts: ImagesOutCounts
    rows: list[ImagesOutRowsItem]
    warnings: list[ImagesOutWarningsItem]
    images_uploaded: int
    created_at: str
    matched_images: int
    images_in_zip: int


class ImagesOutCounts(CamelModel):
    rows: int
    valid: int
    invalid: int


class ImagesOutRowsItem(CamelModel):
    line: int
    sku: str
    name: str
    status: str
    errors: list[ImagesOutRowsItemErrorsItem]
    image_names: list[str]


class ImagesOutRowsItemErrorsItem(CamelModel):
    field: str
    message: str


class ImagesOutWarningsItem(CamelModel):
    type: str
    file: str
    line: int | None = None
    sku: str | None = None


class PreviewOut(CamelModel):
    import_id: str
    status: str
    counts: PreviewOutCounts
    rows: list[PreviewOutRowsItem]
    warnings: list[PreviewOutWarningsItem]
    images_uploaded: int
    created_at: str


class PreviewOutCounts(CamelModel):
    rows: int
    valid: int
    invalid: int


class PreviewOutRowsItem(CamelModel):
    line: int
    sku: str
    name: str
    status: str
    errors: list[PreviewOutRowsItemErrorsItem]
    image_names: list[str]


class PreviewOutRowsItemErrorsItem(CamelModel):
    field: str
    message: str


class PreviewOutWarningsItem(CamelModel):
    type: str
    column: str


class BrandsOut(CamelModel):
    data: list[BrandsOutDataItem]


class BrandsOutDataItem(CamelModel):
    id: str
    name: str
    slug: str
    enabled: bool
    product_count: int
    updated_at: str
    version: Any = None


class CategoriesOut(CamelModel):
    data: list[CategoriesOutDataItem]


class CategoriesOutDataItem(CamelModel):
    id: str
    name: str
    slug: str
    description: str = ""
    image: CategoriesOutDataItemImage | None = None
    sort_order: int
    enabled: bool
    show_on_home: bool
    parent_id: Any = None
    children: list[CategoriesOutDataItemChildrenItem]
    spec_fields: list[CategoriesOutDataItemSpecFieldsItem]
    product_count: int
    version: Any = None


class CategoriesOutDataItemImage(CamelModel):
    id: str
    url: str
    alt: str
    is_primary: bool
    sort_order: int


class CategoriesOutDataItemChildrenItem(CamelModel):
    id: str
    name: str
    slug: str
    description: str = ""
    image: Any = None
    sort_order: int
    enabled: bool
    show_on_home: bool
    parent_id: str
    children: list[CategoriesOutDataItemChildrenItemChildrenItem]
    spec_fields: list[Any]
    product_count: int
    version: Any = None


class CategoriesOutDataItemChildrenItemChildrenItem(CamelModel):
    id: str
    name: str
    slug: str
    description: str = ""
    image: Any = None
    sort_order: int
    enabled: bool
    show_on_home: bool
    parent_id: str
    children: list[Any]
    spec_fields: list[Any]
    product_count: int
    version: Any = None


class CategoriesOutDataItemSpecFieldsItem(CamelModel):
    id: str
    key: str
    label: str
    type: str
    unit: str | None = None
    required: bool
    filterable: bool
    sort_order: int


class CatalogueCategoryOut(CamelModel):
    id: str
    name: str
    slug: str
    description: str = ""
    image: CatalogueCategoryOutImage
    sort_order: int
    enabled: bool
    show_on_home: bool
    parent_id: Any = None
    children: list[CatalogueCategoryOutChildrenItem]
    spec_fields: list[CatalogueCategoryOutSpecFieldsItem]
    product_count: int
    version: Any = None


class CatalogueCategoryOutImage(CamelModel):
    id: str
    url: str
    alt: str
    is_primary: bool
    sort_order: int


class CatalogueCategoryOutChildrenItem(CamelModel):
    id: str
    name: str
    slug: str
    description: str = ""
    image: Any = None
    sort_order: int
    enabled: bool
    show_on_home: bool
    parent_id: str
    children: list[CatalogueCategoryOutChildrenItemChildrenItem]
    spec_fields: list[Any]
    product_count: int
    version: Any = None


class CatalogueCategoryOutChildrenItemChildrenItem(CamelModel):
    id: str
    name: str
    slug: str
    description: str = ""
    image: Any = None
    sort_order: int
    enabled: bool
    show_on_home: bool
    parent_id: str
    children: list[Any]
    spec_fields: list[Any]
    product_count: int
    version: Any = None


class CatalogueCategoryOutSpecFieldsItem(CamelModel):
    id: str
    key: str
    label: str
    type: str
    unit: str | None = None
    required: bool
    filterable: bool
    sort_order: int


class DealsOut(CamelModel):
    data: list[DealsOutDataItem]


class DealsOutDataItem(CamelModel):
    id: str
    name: str
    placement: str
    discount_type: str
    value: float
    ends_at: str


class CatalogueListProductsOut(CamelModel):
    data: list[CatalogueListProductsOutDataItem]
    page: CatalogueListProductsOutPage
    no_results: CatalogueListProductsOutNoResults | None = None
    facets: CatalogueListProductsOutFacets | None = None


class CatalogueListProductsOutDataItem(CamelModel):
    id: str
    slug: str
    sku: str
    name: str
    brand: CatalogueListProductsOutDataItemBrand
    category: CatalogueListProductsOutDataItemCategory
    primary_image: CatalogueListProductsOutDataItemPrimaryImage
    price: CatalogueListProductsOutDataItemPrice
    rating: CatalogueListProductsOutDataItemRating
    availability: CatalogueListProductsOutDataItemAvailability
    badges: list[str]
    spec_highlights: list[CatalogueListProductsOutDataItemSpecHighlightsItem]


class CatalogueListProductsOutDataItemBrand(CamelModel):
    id: str
    name: str


class CatalogueListProductsOutDataItemCategory(CamelModel):
    id: str
    name: str
    slug: str
    path: list[str]


class CatalogueListProductsOutDataItemPrimaryImage(CamelModel):
    id: str
    url: str
    alt: str
    is_primary: bool
    sort_order: int


class CatalogueListProductsOutDataItemPrice(CamelModel):
    selling_paise: int
    mrp_paise: int | None = None
    discount_percent: int | None = None
    tax_inclusive: bool
    gst_rate_percent: float
    active_deal: CatalogueListProductsOutDataItemPriceActiveDeal | None = None


class CatalogueListProductsOutDataItemPriceActiveDeal(CamelModel):
    deal_id: str
    name: str
    ends_at: str


class CatalogueListProductsOutDataItemRating(CamelModel):
    average: float
    count: int


class CatalogueListProductsOutDataItemAvailability(CamelModel):
    state: str
    available: int
    expected_available_on: str | None = None


class CatalogueListProductsOutDataItemSpecHighlightsItem(CamelModel):
    key: str
    label: str
    value: str
    numeric: float | None = None
    unit: str | None = None


class CatalogueListProductsOutPage(CamelModel):
    limit: int
    next_cursor: str | None = None
    has_more: bool
    total: int | None = None
    total_is_estimate: bool | None = None


class CatalogueListProductsOutNoResults(CamelModel):
    query: str
    suggested_products: list[CatalogueListProductsOutNoResultsSuggestedProductsItem]


class CatalogueListProductsOutNoResultsSuggestedProductsItem(CamelModel):
    id: str
    slug: str
    sku: str
    name: str
    brand: CatalogueListProductsOutNoResultsSuggestedProductsItemBrand
    category: CatalogueListProductsOutNoResultsSuggestedProductsItemCategory
    primary_image: CatalogueListProductsOutNoResultsSuggestedProductsItemPrimaryImage
    price: CatalogueListProductsOutNoResultsSuggestedProductsItemPrice
    rating: CatalogueListProductsOutNoResultsSuggestedProductsItemRating
    availability: CatalogueListProductsOutNoResultsSuggestedProductsItemAvailability
    badges: list[str]
    spec_highlights: list[CatalogueListProductsOutNoResultsSuggestedProductsItemSpecHighlightsItem]


class CatalogueListProductsOutNoResultsSuggestedProductsItemBrand(CamelModel):
    id: str
    name: str


class CatalogueListProductsOutNoResultsSuggestedProductsItemCategory(CamelModel):
    id: str
    name: str
    slug: str
    path: list[str]


class CatalogueListProductsOutNoResultsSuggestedProductsItemPrimaryImage(CamelModel):
    id: str
    url: str
    alt: str
    is_primary: bool
    sort_order: int


class CatalogueListProductsOutNoResultsSuggestedProductsItemPrice(CamelModel):
    selling_paise: int
    mrp_paise: int
    discount_percent: int
    tax_inclusive: bool
    gst_rate_percent: float
    active_deal: CatalogueListProductsOutNoResultsSuggestedProductsItemPriceActiveDeal | None = None


class CatalogueListProductsOutNoResultsSuggestedProductsItemPriceActiveDeal(CamelModel):
    deal_id: str
    name: str
    ends_at: str


class CatalogueListProductsOutNoResultsSuggestedProductsItemRating(CamelModel):
    average: float
    count: int


class CatalogueListProductsOutNoResultsSuggestedProductsItemAvailability(CamelModel):
    state: str
    available: int
    expected_available_on: Any = None


class CatalogueListProductsOutNoResultsSuggestedProductsItemSpecHighlightsItem(CamelModel):
    key: str
    label: str
    value: str
    numeric: float | None = None
    unit: str | None = None


class CatalogueListProductsOutFacets(CamelModel):
    categories: list[CatalogueListProductsOutFacetsCategoriesItem]
    brands: list[CatalogueListProductsOutFacetsBrandsItem]
    availability: list[CatalogueListProductsOutFacetsAvailabilityItem]
    price: CatalogueListProductsOutFacetsPrice
    specs: list[CatalogueListProductsOutFacetsSpecsItem]


class CatalogueListProductsOutFacetsCategoriesItem(CamelModel):
    id: str
    value: str
    slug: str
    count: int


class CatalogueListProductsOutFacetsBrandsItem(CamelModel):
    id: str
    name: str
    count: int


class CatalogueListProductsOutFacetsAvailabilityItem(CamelModel):
    value: str
    count: int


class CatalogueListProductsOutFacetsPrice(CamelModel):
    min_paise: int
    max_paise: int


class CatalogueListProductsOutFacetsSpecsItem(CamelModel):
    key: str
    label: str
    type: str
    unit: str | None = None
    min: float | None = None
    max: float | None = None
    options: list[CatalogueListProductsOutFacetsSpecsItemOptionsItem] | None = None


class CatalogueListProductsOutFacetsSpecsItemOptionsItem(CamelModel):
    value: str
    count: int


class CatalogueProductDetailOut(CamelModel):
    id: str
    slug: str
    sku: str
    name: str
    brand: CatalogueProductDetailOutBrand
    category: CatalogueProductDetailOutCategory
    primary_image: CatalogueProductDetailOutPrimaryImage
    price: CatalogueProductDetailOutPrice
    rating: CatalogueProductDetailOutRating
    availability: CatalogueProductDetailOutAvailability
    badges: list[str]
    spec_highlights: list[CatalogueProductDetailOutSpecHighlightsItem]
    description: str
    use_case: str
    model_number_: str = Field(..., alias="modelNumber")
    mpn: str
    images: list[CatalogueProductDetailOutImagesItem]
    specs: list[CatalogueProductDetailOutSpecsItem]
    compliance_notes: str
    dgca: CatalogueProductDetailOutDgca
    hsn: str
    replacement_window_days: int
    tax_breakdown: CatalogueProductDetailOutTaxBreakdown
    related_product_ids: list[str]
    canonical_url: str


class CatalogueProductDetailOutBrand(CamelModel):
    id: str
    name: str


class CatalogueProductDetailOutCategory(CamelModel):
    id: str
    name: str
    slug: str
    path: list[str]


class CatalogueProductDetailOutPrimaryImage(CamelModel):
    id: str
    url: str
    alt: str
    is_primary: bool
    sort_order: int


class CatalogueProductDetailOutPrice(CamelModel):
    selling_paise: int
    mrp_paise: int | None = None
    discount_percent: int | None = None
    tax_inclusive: bool
    gst_rate_percent: float
    active_deal: CatalogueProductDetailOutPriceActiveDeal | None = None


class CatalogueProductDetailOutPriceActiveDeal(CamelModel):
    deal_id: str
    name: str
    ends_at: str


class CatalogueProductDetailOutRating(CamelModel):
    average: float
    count: int


class CatalogueProductDetailOutAvailability(CamelModel):
    state: str
    available: int
    expected_available_on: Any = None


class CatalogueProductDetailOutSpecHighlightsItem(CamelModel):
    key: str
    label: str
    value: str
    numeric: float | None = None
    unit: str | None = None


class CatalogueProductDetailOutImagesItem(CamelModel):
    id: str
    url: str
    alt: str
    is_primary: bool
    sort_order: int


class CatalogueProductDetailOutSpecsItem(CamelModel):
    key: str
    label: str
    value: str
    numeric: float | None = None
    unit: str | None = None


class CatalogueProductDetailOutDgca(CamelModel):
    applies: bool
    prominent: bool
    notes: str
    source: str | None = None


class CatalogueProductDetailOutTaxBreakdown(CamelModel):
    base_paise: int
    gst_total_paise: int
    intra_state: CatalogueProductDetailOutTaxBreakdownIntraState
    inter_state: CatalogueProductDetailOutTaxBreakdownInterState


class CatalogueProductDetailOutTaxBreakdownIntraState(CamelModel):
    cgst_paise: int
    sgst_paise: int


class CatalogueProductDetailOutTaxBreakdownInterState(CamelModel):
    igst_paise: int


class ProductRelatedOut(CamelModel):
    data: list[ProductRelatedOutDataItem]


class ProductRelatedOutDataItem(CamelModel):
    id: str
    slug: str
    sku: str
    name: str
    brand: ProductRelatedOutDataItemBrand
    category: ProductRelatedOutDataItemCategory
    primary_image: ProductRelatedOutDataItemPrimaryImage
    price: ProductRelatedOutDataItemPrice
    rating: ProductRelatedOutDataItemRating
    availability: ProductRelatedOutDataItemAvailability
    badges: list[str]
    spec_highlights: list[ProductRelatedOutDataItemSpecHighlightsItem]


class ProductRelatedOutDataItemBrand(CamelModel):
    id: str
    name: str


class ProductRelatedOutDataItemCategory(CamelModel):
    id: str
    name: str
    slug: str
    path: list[str]


class ProductRelatedOutDataItemPrimaryImage(CamelModel):
    id: str
    url: str
    alt: str
    is_primary: bool
    sort_order: int


class ProductRelatedOutDataItemPrice(CamelModel):
    selling_paise: int
    mrp_paise: int | None = None
    discount_percent: int | None = None
    tax_inclusive: bool
    gst_rate_percent: float
    active_deal: ProductRelatedOutDataItemPriceActiveDeal | None = None


class ProductRelatedOutDataItemPriceActiveDeal(CamelModel):
    deal_id: str
    name: str
    ends_at: str


class ProductRelatedOutDataItemRating(CamelModel):
    average: float
    count: int


class ProductRelatedOutDataItemAvailability(CamelModel):
    state: str
    available: int
    expected_available_on: Any = None


class ProductRelatedOutDataItemSpecHighlightsItem(CamelModel):
    key: str
    label: str
    value: str
    numeric: float | None = None
    unit: str | None = None


class ProductReviewsOut(CamelModel):
    data: list[ProductReviewsOutDataItem]
    page: ProductReviewsOutPage
    summary: ProductReviewsOutSummary


class ProductReviewsOutDataItem(CamelModel):
    id: str
    author: ProductReviewsOutDataItemAuthor
    rating: int
    title: str
    body: str
    verified_purchase: bool
    created_at: str
    media: list[ReviewMediaOut] = Field(default_factory=list)


class ProductReviewsOutDataItemAuthor(CamelModel):
    display_name: str
    initials: str


class ProductReviewsOutPage(CamelModel):
    limit: int
    next_cursor: str | None = None
    has_more: bool


class ProductReviewsOutSummary(CamelModel):
    average: float
    count: int
    distribution: dict[str, int]


class StorefrontConfigOut(CamelModel):
    free_shipping_threshold_paise: int
    replacement_window_days: int
    support_email: str
    sales_email: str
    support_phone: str
    tax_inclusive_prices: bool
    payment_methods: list[str]
    currency: str


class StorefrontHomeOut(CamelModel):
    version: int
    server_time: str
    hero: StorefrontHomeOutHero
    categories: list[StorefrontHomeOutCategoriesItem]
    todays_deal: StorefrontHomeOutTodaysDeal | None = None
    week_deals: list[StorefrontHomeOutWeekDealsItem]
    popular_products: list[StorefrontHomeOutPopularProductsItem]
    benefits: list[StorefrontHomeOutBenefitsItem]


class StorefrontHomeOutHero(CamelModel):
    section_template: str
    cards: list[StorefrontHomeOutHeroCardsItem]


class StorefrontHomeOutHeroCardsItem(CamelModel):
    id: str
    image: StorefrontHomeOutHeroCardsItemImage
    accent: str
    enabled: bool
    eyebrow: str
    cta_label: str
    headline: str
    sort_order: int
    description: str
    destination: StorefrontHomeOutHeroCardsItemDestination
    card_template: str


class StorefrontHomeOutHeroCardsItemImage(CamelModel):
    id: str
    url: str
    alt: str


class StorefrontHomeOutHeroCardsItemDestination(CamelModel):
    type: str
    value: str


class StorefrontHomeOutCategoriesItem(CamelModel):
    id: str
    category_id: str
    label: str
    image: StorefrontHomeOutCategoriesItemImage
    destination: StorefrontHomeOutCategoriesItemDestination
    enabled: bool
    sort_order: int


class StorefrontHomeOutCategoriesItemImage(CamelModel):
    id: str
    url: str
    alt: str


class StorefrontHomeOutCategoriesItemDestination(CamelModel):
    type: str
    value: str


class StorefrontHomeOutTodaysDeal(CamelModel):
    deal: StorefrontHomeOutTodaysDealDeal
    product: StorefrontHomeOutTodaysDealProduct


class StorefrontHomeOutTodaysDealDeal(CamelModel):
    id: str
    name: str
    placement: str
    discount_type: str
    value: float
    ends_at: str


class StorefrontHomeOutTodaysDealProduct(CamelModel):
    id: str
    slug: str
    sku: str
    name: str
    brand: StorefrontHomeOutTodaysDealProductBrand
    category: StorefrontHomeOutTodaysDealProductCategory
    primary_image: StorefrontHomeOutTodaysDealProductPrimaryImage
    price: StorefrontHomeOutTodaysDealProductPrice
    rating: StorefrontHomeOutTodaysDealProductRating
    availability: StorefrontHomeOutTodaysDealProductAvailability
    badges: list[str]
    spec_highlights: list[StorefrontHomeOutTodaysDealProductSpecHighlightsItem]


class StorefrontHomeOutTodaysDealProductBrand(CamelModel):
    id: str
    name: str


class StorefrontHomeOutTodaysDealProductCategory(CamelModel):
    id: str
    name: str
    slug: str
    path: list[str]


class StorefrontHomeOutTodaysDealProductPrimaryImage(CamelModel):
    id: str
    url: str
    alt: str
    is_primary: bool
    sort_order: int


class StorefrontHomeOutTodaysDealProductPrice(CamelModel):
    selling_paise: int
    mrp_paise: int
    discount_percent: int
    tax_inclusive: bool
    gst_rate_percent: float
    active_deal: StorefrontHomeOutTodaysDealProductPriceActiveDeal


class StorefrontHomeOutTodaysDealProductPriceActiveDeal(CamelModel):
    deal_id: str
    name: str
    ends_at: str


class StorefrontHomeOutTodaysDealProductRating(CamelModel):
    average: float
    count: int


class StorefrontHomeOutTodaysDealProductAvailability(CamelModel):
    state: str
    available: int
    expected_available_on: Any = None


class StorefrontHomeOutTodaysDealProductSpecHighlightsItem(CamelModel):
    key: str
    label: str
    value: str
    numeric: float | None = None
    unit: str | None = None


class StorefrontHomeOutWeekDealsItem(CamelModel):
    deal: StorefrontHomeOutWeekDealsItemDeal
    product: StorefrontHomeOutWeekDealsItemProduct


class StorefrontHomeOutWeekDealsItemDeal(CamelModel):
    id: str
    name: str
    placement: str
    discount_type: str
    value: float
    ends_at: str


class StorefrontHomeOutWeekDealsItemProduct(CamelModel):
    id: str
    slug: str
    sku: str
    name: str
    brand: StorefrontHomeOutWeekDealsItemProductBrand
    category: StorefrontHomeOutWeekDealsItemProductCategory
    primary_image: StorefrontHomeOutWeekDealsItemProductPrimaryImage
    price: StorefrontHomeOutWeekDealsItemProductPrice
    rating: StorefrontHomeOutWeekDealsItemProductRating
    availability: StorefrontHomeOutWeekDealsItemProductAvailability
    badges: list[str]
    spec_highlights: list[StorefrontHomeOutWeekDealsItemProductSpecHighlightsItem]


class StorefrontHomeOutWeekDealsItemProductBrand(CamelModel):
    id: str
    name: str


class StorefrontHomeOutWeekDealsItemProductCategory(CamelModel):
    id: str
    name: str
    slug: str
    path: list[str]


class StorefrontHomeOutWeekDealsItemProductPrimaryImage(CamelModel):
    id: str
    url: str
    alt: str
    is_primary: bool
    sort_order: int


class StorefrontHomeOutWeekDealsItemProductPrice(CamelModel):
    selling_paise: int
    mrp_paise: int
    discount_percent: int
    tax_inclusive: bool
    gst_rate_percent: float
    active_deal: StorefrontHomeOutWeekDealsItemProductPriceActiveDeal


class StorefrontHomeOutWeekDealsItemProductPriceActiveDeal(CamelModel):
    deal_id: str
    name: str
    ends_at: str


class StorefrontHomeOutWeekDealsItemProductRating(CamelModel):
    average: float
    count: int


class StorefrontHomeOutWeekDealsItemProductAvailability(CamelModel):
    state: str
    available: int
    expected_available_on: Any = None


class StorefrontHomeOutWeekDealsItemProductSpecHighlightsItem(CamelModel):
    key: str
    label: str
    value: str
    numeric: float | None = None
    unit: str | None = None


class StorefrontHomeOutPopularProductsItem(CamelModel):
    id: str
    slug: str
    sku: str
    name: str
    brand: StorefrontHomeOutPopularProductsItemBrand
    category: StorefrontHomeOutPopularProductsItemCategory
    primary_image: StorefrontHomeOutPopularProductsItemPrimaryImage
    price: StorefrontHomeOutPopularProductsItemPrice
    rating: StorefrontHomeOutPopularProductsItemRating
    availability: StorefrontHomeOutPopularProductsItemAvailability
    badges: list[str]
    spec_highlights: list[StorefrontHomeOutPopularProductsItemSpecHighlightsItem]


class StorefrontHomeOutPopularProductsItemBrand(CamelModel):
    id: str
    name: str


class StorefrontHomeOutPopularProductsItemCategory(CamelModel):
    id: str
    name: str
    slug: str
    path: list[str]


class StorefrontHomeOutPopularProductsItemPrimaryImage(CamelModel):
    id: str
    url: str
    alt: str
    is_primary: bool
    sort_order: int


class StorefrontHomeOutPopularProductsItemPrice(CamelModel):
    selling_paise: int
    mrp_paise: int | None = None
    discount_percent: int | None = None
    tax_inclusive: bool
    gst_rate_percent: float
    active_deal: StorefrontHomeOutPopularProductsItemPriceActiveDeal | None = None


class StorefrontHomeOutPopularProductsItemPriceActiveDeal(CamelModel):
    deal_id: str
    name: str
    ends_at: str


class StorefrontHomeOutPopularProductsItemRating(CamelModel):
    average: float
    count: int


class StorefrontHomeOutPopularProductsItemAvailability(CamelModel):
    state: str
    available: int
    expected_available_on: str | None = None


class StorefrontHomeOutPopularProductsItemSpecHighlightsItem(CamelModel):
    key: str
    label: str
    value: str
    numeric: float | None = None
    unit: str | None = None


class StorefrontHomeOutBenefitsItem(CamelModel):
    icon: str
    text: str
    title: str


class StorefrontNavigationOut(CamelModel):
    data: list[StorefrontNavigationOutDataItem]


class StorefrontNavigationOutDataItem(CamelModel):
    name: str
    slug: str
    image: StorefrontNavigationOutDataItemImage | None = None
    subcategories: list[StorefrontNavigationOutDataItemSubcategoriesItem]


class StorefrontNavigationOutDataItemImage(CamelModel):
    id: str
    url: str
    alt: str
    is_primary: bool
    sort_order: int


class StorefrontNavigationOutDataItemSubcategoriesItem(CamelModel):
    group: str
    label: str
    slug: str


class SuggestionsOut(CamelModel):
    products: list[SuggestionsOutProductsItem]
    categories: list[SuggestionsOutCategoriesItem]
    brands: list[SuggestionsOutBrandsItem]


class SuggestionsOutProductsItem(CamelModel):
    id: str
    slug: str
    name: str
    brand: str
    category: str
    price_paise: int
    availability: str
    image: SuggestionsOutProductsItemImage


class SuggestionsOutProductsItemImage(CamelModel):
    id: str
    url: str
    alt: str
    is_primary: bool
    sort_order: int


class SuggestionsOutCategoriesItem(CamelModel):
    name: str
    slug: str


class SuggestionsOutBrandsItem(CamelModel):
    id: str
    name: str
    slug: str
