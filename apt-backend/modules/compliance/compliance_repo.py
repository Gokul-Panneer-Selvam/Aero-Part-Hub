"""Database access for compliance (ORM): policy versions, DGCA settings and customer data rights (export and erasure)."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from schemas.auth_schema import Address, AuthSession, AuthToken, Customer, Notification, OAuthIdentity, OtpChallenge, StaffMember, StaffRole, WishlistItem
from schemas.catalogue_schema import Category, Product, Review, SiteSetting
from schemas.commerce_schema import Cart, Order, QuoteRequest
from schemas.compliance_schema import PolicyVersion, PrivacyRequest
from schemas.inventory_schema import BackInStockSubscription
from schemas.notification_schema import ConsentEvent, NotificationPreference, PushDevice
from schemas.order_schema import ReplacementRequest
from schemas.support_schema import ChatConversation, ChatMessage, SupportTicket

OPEN_ORDER = ("placed", "processing", "packed", "shipped")
OPEN_REPLACEMENT = ("requested", "information_needed", "approved", "stock_waiting")


class ComplianceRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    def flush(self) -> None:
        self.s.flush()

    # ── policies ──
    def published_policy(self, slug: str) -> PolicyVersion | None:
        return self.s.execute(select(PolicyVersion).where(PolicyVersion.slug == slug, PolicyVersion.status == "published")).scalar_one_or_none()

    def latest_policy(self, slug: str, status: str) -> PolicyVersion | None:
        return self.s.execute(select(PolicyVersion).where(PolicyVersion.slug == slug, PolicyVersion.status == status).order_by(PolicyVersion.version.desc())).scalars().first()

    def policy_versions(self, slug: str) -> list[PolicyVersion]:
        return list(self.s.execute(select(PolicyVersion).where(PolicyVersion.slug == slug).order_by(PolicyVersion.version.desc())).scalars())

    def policy_version(self, slug: str, number: int) -> PolicyVersion | None:
        return self.s.execute(select(PolicyVersion).where(PolicyVersion.slug == slug, PolicyVersion.version == number)).scalar_one_or_none()

    def next_policy_version(self, slug: str) -> int:
        return (self.s.execute(select(func.max(PolicyVersion.version)).where(PolicyVersion.slug == slug)).scalar() or 0) + 1

    def has_policy(self, slug: str) -> bool:
        return self.s.execute(select(PolicyVersion.id).where(PolicyVersion.slug == slug)).first() is not None

    def add_policy(self, row: PolicyVersion) -> None:
        self.s.add(row)

    def delete_policy(self, row: PolicyVersion) -> None:
        self.s.delete(row)

    def replacement_window_range(self) -> tuple[int | None, int | None]:
        lo, hi = self.s.execute(select(func.min(Product.replacement_window_days), func.max(Product.replacement_window_days)).where(Product.publication == "on_sale")).one()
        return lo, hi

    # ── DGCA ──
    def get_setting(self, key: str) -> SiteSetting | None:
        return self.s.get(SiteSetting, key)

    def add_setting(self, key: str, value: dict[str, Any]) -> None:
        self.s.add(SiteSetting(key=key, value=value))

    def category_paths(self, slugs: list[str]) -> list[str]:
        return [r.path for r in self.s.execute(select(Category).where(Category.slug.in_(slugs))).scalars()] if slugs else []

    def category_exists(self, slug: str) -> bool:
        return self.s.execute(select(Category.id).where(Category.slug == slug)).first() is not None

    def products_without_notes(self, path_prefixes: list[str]) -> list[Any]:
        stmt = (
            select(Product.id, Product.sku, Product.name, Product.publication).join(Category, Category.id == Product.category_id)
            .where(func.trim(Product.compliance_notes) == "", or_(*[Category.path.like(p + "%") for p in path_prefixes])).order_by(Product.name, Product.id)
        )
        return list(self.s.execute(stmt).all())

    # ── privacy requests ──
    def get_customer(self, customer_id: str) -> Customer | None:
        return self.s.get(Customer, customer_id)

    def open_request_of(self, customer_id: str) -> PrivacyRequest | None:
        return self.s.execute(select(PrivacyRequest).where(PrivacyRequest.customer_id == customer_id, PrivacyRequest.status == "requested")).scalar_one_or_none()

    def add_request(self, r: PrivacyRequest) -> None:
        self.s.add(r)
        self.s.flush()

    def get_request(self, request_id: str) -> PrivacyRequest | None:
        return self.s.get(PrivacyRequest, request_id)

    def requests_of(self, customer_id: str) -> list[PrivacyRequest]:
        return list(self.s.execute(select(PrivacyRequest).where(PrivacyRequest.customer_id == customer_id).order_by(PrivacyRequest.requested_at.desc())).scalars())

    def requests(self, status: str | None) -> list[PrivacyRequest]:
        stmt = select(PrivacyRequest).order_by(PrivacyRequest.requested_at.desc())
        if status:
            stmt = stmt.where(PrivacyRequest.status == status)
        return list(self.s.execute(stmt).scalars())

    def owner_emails(self, role: str) -> list[str]:
        stmt = select(StaffMember.email).join(StaffRole, StaffRole.staff_id == StaffMember.id).where(StaffMember.state == "active", StaffRole.role == role).distinct()
        return sorted(self.s.execute(stmt).scalars())

    # ── data export ──
    def addresses_of(self, customer_id: str) -> list[Address]:
        return list(self.s.execute(select(Address).where(Address.customer_id == customer_id, Address.deleted_at.is_(None)).order_by(Address.created_at)).scalars())

    def orders_of(self, customer_id: str) -> list[Order]:
        return list(self.s.execute(select(Order).where(Order.customer_id == customer_id).order_by(Order.placed_at)).scalars())

    def quotes_of(self, customer_id: str, email: str) -> list[QuoteRequest]:
        return list(self.s.execute(select(QuoteRequest).where(or_(QuoteRequest.customer_id == customer_id, func.lower(QuoteRequest.email) == email.lower())).order_by(QuoteRequest.created_at)).scalars())

    def tickets_of(self, customer_id: str) -> list[SupportTicket]:
        return list(self.s.execute(select(SupportTicket).where(SupportTicket.customer_id == customer_id).order_by(SupportTicket.created_at)).scalars())

    def chat_messages_of(self, customer_id: str) -> list[ChatMessage]:
        stmt = select(ChatMessage).join(ChatConversation, ChatConversation.id == ChatMessage.conversation_id).where(ChatConversation.customer_id == customer_id).order_by(ChatMessage.created_at, ChatMessage.seq)
        return list(self.s.execute(stmt).scalars())

    def wishlist_product_ids(self, customer_id: str) -> list[str]:
        return list(self.s.execute(select(WishlistItem.product_id).where(WishlistItem.customer_id == customer_id)).scalars())

    def reviews_of(self, customer_id: str) -> list[Review]:
        return list(self.s.execute(select(Review).where(Review.customer_id == customer_id).order_by(Review.created_at)).scalars())

    def preferences_of(self, customer_id: str) -> NotificationPreference | None:
        return self.s.get(NotificationPreference, customer_id)

    def consent_events_of(self, customer_id: str) -> list[ConsentEvent]:
        return list(self.s.execute(select(ConsentEvent).where(ConsentEvent.customer_id == customer_id).order_by(ConsentEvent.at)).scalars())

    def push_devices_of(self, customer_id: str) -> list[PushDevice]:
        return list(self.s.execute(select(PushDevice).where(PushDevice.owner_type == "customer", PushDevice.owner_id == customer_id)).scalars())

    # ── erasure ──
    def open_obligations(self, customer_id: str) -> list[dict[str, str]]:
        out = [{"kind": "order", "reference": r.order_number, "status": r.status} for r in self.s.execute(select(Order.order_number, Order.status).where(Order.customer_id == customer_id, Order.status.in_(OPEN_ORDER)).order_by(Order.placed_at))]
        out += [{"kind": "replacement", "reference": r.reference, "status": r.status} for r in self.s.execute(select(ReplacementRequest.reference, ReplacementRequest.status).where(ReplacementRequest.customer_id == customer_id, ReplacementRequest.status.in_(OPEN_REPLACEMENT)))]
        out += [{"kind": "ticket", "reference": r.reference, "status": r.status} for r in self.s.execute(select(SupportTicket.reference, SupportTicket.status).where(SupportTicket.customer_id == customer_id, SupportTicket.status != "resolved"))]
        return out

    def erase_personal_data(self, customer_id: str, email: str, placeholder_email: str, now: datetime) -> None:
        """Remove what identifies the customer; orders, invoices and payments stay (tax law)."""
        e, s = email.lower(), self.s
        s.execute(delete(AuthSession).where(AuthSession.realm == "customer", AuthSession.subject_id == customer_id))
        s.execute(delete(AuthToken).where(AuthToken.subject_id == customer_id))
        s.execute(delete(OtpChallenge).where(OtpChallenge.subject_id == customer_id))
        s.execute(delete(OAuthIdentity).where(OAuthIdentity.customer_id == customer_id))
        s.execute(delete(WishlistItem).where(WishlistItem.customer_id == customer_id))
        s.execute(delete(Cart).where(Cart.customer_id == customer_id))
        s.execute(delete(PushDevice).where(PushDevice.owner_type == "customer", PushDevice.owner_id == customer_id))
        s.execute(delete(NotificationPreference).where(NotificationPreference.customer_id == customer_id))
        s.execute(delete(ConsentEvent).where(ConsentEvent.customer_id == customer_id))
        s.execute(delete(Notification).where(or_(Notification.customer_id == customer_id, func.lower(Notification.recipient) == e)))
        s.execute(delete(BackInStockSubscription).where(func.lower(BackInStockSubscription.email) == e))
        s.execute(update(ChatMessage).where(ChatMessage.conversation_id.in_(select(ChatConversation.id).where(ChatConversation.customer_id == customer_id))).values(text="[removed at the customer's request]", product_ids=[]))
        s.execute(update(ChatConversation).where(ChatConversation.customer_id == customer_id).values(customer_id=None))
        s.execute(update(QuoteRequest).where(or_(QuoteRequest.customer_id == customer_id, func.lower(QuoteRequest.email) == e)).values(contact_name="Removed", phone="", email=placeholder_email, gstin=None, notes="", delivery_location=None, customer_id=None))
        s.execute(update(Review).where(Review.customer_id == customer_id).values(author_name="Deleted customer", customer_id=None))
        s.execute(update(Address).where(Address.customer_id == customer_id).values(recipient="Removed", phone="", line1="Removed", line2="", deleted_at=func.coalesce(Address.deleted_at, now), is_default=False))
