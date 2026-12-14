"""Customer profile, address book, wishlist and the Business Buyer auto-tag (FR-027, FR-028)."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from utils.id_util import new_id
from schemas.auth_schema import Address, Customer
from modules.user.user_repo import UserRepo
from utils.india_util import is_valid_gstin, normalise_phone, resolve_state, PIN_RE
from modules.auth.auth_service import customer_view
from modules.catalogue import catalogue_repo as q
from modules.catalogue.catalogue_service import CatalogueService
from modules.user.user_exceptions import AddressLimit, AddressNotFound, InvalidAddress, InvalidPhone
from utils.exceptions import GstinInvalid, ProductNotFound, ValidationFailed
from modules.user.user_dto import UpdateMeOut
from modules.user.user_dto import CreateAddressOut
from modules.user.user_dto import UpdateAddressOut

MAX_ADDRESSES = 10


def address_view(a: Address) -> dict:
    return {
        "id": a.id, "recipient": a.recipient, "phone": a.phone, "line1": a.line1, "line2": a.line2, "city": a.city, "state": a.state,
        "stateCode": a.state_code, "postalCode": a.postal_code, "type": a.type, "isDefault": a.is_default,
    }


class AccountService:
    def __init__(self, session: Session, customer_id: str) -> None:
        self.s = session
        self.repo = UserRepo(session)
        self.cid = customer_id

    def customer(self) -> Customer:
        return self.repo.get_customer(self.cid)

    # ── profile ──
    def update_profile(self, data: dict) -> UpdateMeOut:
        c = self.customer()
        if "full_name" in data and data["full_name"] is not None:
            name = " ".join(data["full_name"].split())
            if len(name) < 2:
                raise ValidationFailed("Full name is required.", details=[{"field": "fullName", "code": "REQUIRED", "message": "Enter your full name."}])
            c.full_name = name[:100]
        for field, label in (("phone", "phone"), ("alternate_phone", "alternatePhone")):
            if field in data:
                raw = data[field]
                if raw in (None, ""):
                    setattr(c, field, None)
                else:
                    phone = normalise_phone(raw)
                    if not phone:
                        raise InvalidPhone(details=[{"field": label, "code": "INVALID", "message": "10-digit mobile number, optionally with +91."}])
                    setattr(c, field, phone)
        if data.get("notification_channel"):
            c.notification_channel = data["notification_channel"]
        c.version += 1
        return UpdateMeOut.of(customer_view(c))

    # ── business buyer tag (FR-028) ──
    def record_gst_purchase(self, gstin: str) -> dict:
        """Called by checkout when a customer supplies a GSTIN: validates it and tags the account as a Business Buyer."""
        g = (gstin or "").strip().upper()
        if not is_valid_gstin(g):
            raise GstinInvalid(details=[{"field": "gstin", "code": "INVALID", "message": "Check the GSTIN and try again."}])
        c = self.customer()
        c.gstin, c.account_type, c.version = g, "b2b", c.version + 1
        return customer_view(c)

    # ── addresses ──
    def list_addresses(self) -> list[dict]:
        return [address_view(a) for a in self.repo.list_addresses(self.cid)]

    def _get_address(self, address_id: str) -> Address:
        a = self.repo.get_address(address_id)
        if not a or a.customer_id != self.cid or a.deleted_at is not None:
            raise AddressNotFound()  # 404, never 403: do not reveal other customers' ids
        return a

    def _validated(self, data: dict) -> dict:
        errors = []
        state = resolve_state(data["state"])
        if not state:
            errors.append({"field": "state", "code": "UNKNOWN_STATE", "message": "Choose a valid Indian state or union territory."})
        if not PIN_RE.match(data["postal_code"].strip()):
            errors.append({"field": "postalCode", "code": "INVALID", "message": "Enter a 6-digit PIN code."})
        phone = normalise_phone(data["phone"])
        if not phone:
            errors.append({"field": "phone", "code": "INVALID", "message": "Enter a valid phone number."})
        if errors:
            raise InvalidAddress(details=errors)
        return {**data, "state": state[0], "state_code": state[1], "phone": phone, "postal_code": data["postal_code"].strip()}

    def create_address(self, data: dict) -> CreateAddressOut:
        count = self.repo.count_addresses(self.cid)
        if count >= MAX_ADDRESSES:
            raise AddressLimit(f"You can save up to {MAX_ADDRESSES} addresses.")
        v = self._validated(data)
        make_default = bool(v.pop("is_default", False)) or count == 0  # the first address is the default
        a = Address(id=new_id("address"), customer_id=self.cid, is_default=False, **v)
        self.repo.add_address(a)
        if make_default:
            self._set_default(a)
        return CreateAddressOut.of(address_view(a))

    def update_address(self, address_id: str, data: dict) -> UpdateAddressOut:
        a = self._get_address(address_id)
        merged = {"recipient": a.recipient, "phone": a.phone, "line1": a.line1, "line2": a.line2, "city": a.city, "state": a.state, "postal_code": a.postal_code, "type": a.type}
        merged.update({k: v for k, v in data.items() if k != "is_default" and v is not None})
        v = self._validated(merged)
        for k, val in v.items():
            setattr(a, k, val)
        if data.get("is_default"):
            self._set_default(a)
        self.repo.flush()
        return UpdateAddressOut.of(address_view(a))

    def _set_default(self, a: Address) -> None:
        self.repo.clear_other_defaults(self.cid, a.id)
        a.is_default = True
        self.repo.flush()

    def delete_address(self, address_id: str) -> None:
        a = self._get_address(address_id)
        was_default = a.is_default
        a.deleted_at, a.is_default = datetime.now(timezone.utc), False  # soft delete: past orders hold their own snapshot
        self.repo.flush()
        if was_default:
            nxt = self.repo.first_live_address(self.cid)
            if nxt:
                self._set_default(nxt)

    # ── wishlist ──
    def wishlist(self) -> dict:
        ids = self.repo.wishlist_product_ids(self.cid)
        rows = q.rows_by_ids(self.s, ids)
        visible = {r["id"] for r in rows}
        return {"data": CatalogueService(self.s).summaries(rows), "unavailableProductIds": [i for i in ids if i not in visible]}

    def add_to_wishlist(self, product_id: str) -> None:
        p = self.repo.get_product(product_id)
        if not p or p.publication != "on_sale":
            raise ProductNotFound()
        if not self.repo.get_wishlist_item(self.cid, product_id):
            self.repo.add_wishlist_item(self.cid, product_id)

    def remove_from_wishlist(self, product_id: str) -> None:
        item = self.repo.get_wishlist_item(self.cid, product_id)
        if item:
            self.repo.delete(item)

    def merge_wishlist(self, product_ids: list[str]) -> None:
        for pid in dict.fromkeys(product_ids[:100]):
            p = self.repo.get_product(pid)
            if p and p.publication == "on_sale" and not self.repo.get_wishlist_item(self.cid, pid):
                self.repo.add_wishlist_item(self.cid, pid)
