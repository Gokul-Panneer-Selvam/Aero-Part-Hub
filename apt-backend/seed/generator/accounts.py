"""Account domain: synthetic customers with addresses, the named test personas and one staff account per role."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from config import Settings
from schemas import auth_schema as au
from schemas.notification_schema import NotificationPreference
from utils.india_util import gstin_checksum, resolve_state

from seed.generator.config import EMAIL_DOMAIN, SeedConfig, sid
from seed.generator.people_fixtures import AREAS, CITIES, FIRST_NAMES, LAST_NAMES, PERSONAS, STAFF, STREETS


@dataclass
class AddressRec:
    id: str
    recipient: str
    phone: str
    line1: str
    line2: str
    city: str
    state: str
    state_code: str
    postal_code: str
    type: str
    is_default: bool
    deleted_at: datetime | None = None

    def snapshot(self) -> dict:
        """The same shape checkout stores on an order."""
        return {"recipient": self.recipient, "phone": self.phone, "line1": self.line1, "line2": self.line2, "city": self.city, "state": self.state,
                "stateCode": self.state_code, "postalCode": self.postal_code, "type": self.type}


@dataclass
class CustomerRec:
    index: int
    id: str
    persona: str
    name: str
    email: str
    phone: str
    account_type: str
    gstin: str | None
    status: str
    created_at: datetime
    addresses: list[AddressRec] = field(default_factory=list)
    order_weight: float = 0.0  # 0 = never orders


@dataclass
class Accounts:
    customers: list[CustomerRec]
    staff: list[tuple[str, str, str, str]]  # id, role, email, name

    def staff_of(self, role: str) -> tuple[str, str]:
        return next((i, n) for i, r, _e, n in self.staff if r == role)

    def persona(self, key: str) -> CustomerRec:
        return next(c for c in self.customers if c.persona == key)


def phone_number(n: int) -> str:
    return f"+915{n:09d}"


def gstin_for(state_code: str, n: int) -> str:
    first14 = f"{state_code}ZZZSD{n % 10000:04d}Z1Z"
    return first14 + gstin_checksum(first14)


def build(cfg: SeedConfig, settings: Settings) -> Accounts:
    customers = [_customer(cfg, i) for i in range(cfg.profile.customers)]
    domain = settings.staff_email_domains[0]
    staff = [(sid("staff", role), role, f"seed.{alias}@{domain}", f"Sample {alias.title()} Staff") for role, alias in STAFF]
    return Accounts(customers, staff)


def _address(cfg: SeedConfig, customer: int, n: int, recipient: str, phone: str, kind: str, default: bool, city_index: int | None = None) -> AddressRec:
    r = cfg.rng(f"address:{customer}:{n}")
    city, state, pin = CITIES[city_index if city_index is not None else r.randrange(len(CITIES))]
    state, code = resolve_state(state)
    area = r.choice(AREAS)
    return AddressRec(sid("address", customer, n), recipient, phone, f"{r.randint(1, 240)}, {r.choice(STREETS)}", area, city, state, code, f"{pin}{r.randint(1, 99):03d}", kind, default)


def _customer(cfg: SeedConfig, i: int) -> CustomerRec:
    r = cfg.rng(f"customer:{i}")
    persona, name, email = "", f"{r.choice(FIRST_NAMES)} {r.choice(LAST_NAMES)}", ""
    if i < len(PERSONAS):
        persona, name, _purpose = PERSONAS[i]
        email = f"seed.{persona}@{EMAIL_DOMAIN}"
    else:
        email = f"{name.split()[0]}.{name.split()[-1]}{i}@{EMAIL_DOMAIN}".lower().replace("'", "")
    created = cfg.window_start - timedelta(days=r.randint(1, 80), minutes=r.randint(0, 1400))
    rec = CustomerRec(i, sid("customer", i), persona, name, email, phone_number(i + 1), "b2c", None, "active", created)
    if persona == "new":
        rec.created_at = cfg.now - timedelta(days=2)
        return rec
    if persona == "business":
        rec.account_type = "b2b"
        office = _address(cfg, i, 0, name, rec.phone, "office", True, city_index=0)
        rec.gstin, rec.addresses, rec.order_weight = gstin_for(office.state_code, i), [office], 4.0
        return rec
    rec.addresses = [_address(cfg, i, 0, name, rec.phone, "home", True, city_index=0 if persona == "frequent" else None)]
    extra = 4 if persona == "addresses" else (1 if r.random() < 0.2 else 0)
    kinds = ("office", "warehouse", "other", "home")
    rec.addresses += [_address(cfg, i, n, name, rec.phone, kinds[(n - 1) % 4], False) for n in range(1, extra + 1)]
    if persona == "addresses":
        old = _address(cfg, i, 9, name, rec.phone, "other", False)
        old.deleted_at = cfg.now - timedelta(days=30)
        rec.addresses.append(old)
    if persona in ("noorders", "inactive"):
        rec.status = "disabled" if persona == "inactive" else "active"
        return rec
    # a long tail: a few customers order a lot, about a quarter never do
    rec.order_weight = {"frequent": 25.0, "addresses": 3.0, "abandoned": 1.0}.get(persona) or (0.0 if r.random() < 0.25 else r.paretovariate(1.6))
    return rec


def rows(cfg: SeedConfig, accounts: Accounts, password_hash: str):
    """Only personas and staff can sign in; ordinary synthetic customers have no password."""
    for c in accounts.customers:
        # registering signs a customer in, so every account has signed in at least once
        last_login = min(cfg.now, c.created_at + timedelta(days=(c.index * 7) % 30, hours=1))
        yield au.Customer, {"id": c.id, "full_name": c.name, "email": c.email, "email_verified_at": c.created_at, "password_hash": password_hash if c.persona else None, "phone": c.phone,
                            "account_type": c.account_type, "gstin": c.gstin, "status": c.status, "last_login_at": last_login, "created_at": c.created_at, "updated_at": c.created_at}
        for a in c.addresses:
            yield au.Address, {"id": a.id, "customer_id": c.id, "recipient": a.recipient, "phone": a.phone, "line1": a.line1, "line2": a.line2, "city": a.city, "state": a.state,
                               "state_code": a.state_code, "postal_code": a.postal_code, "type": a.type, "is_default": a.is_default, "deleted_at": a.deleted_at, "created_at": c.created_at}
        if c.index % 3 == 0:
            yield NotificationPreference, {"customer_id": c.id, "marketing_email": c.index % 2 == 0, "marketing_push": False, "updated_at": c.created_at}
    since = cfg.window_start - timedelta(days=120)
    domain = accounts.staff[0][2].split("@")[1]
    former = (sid("staff", "former"), "support", f"seed.former@{domain}", "Sample Former Staff")
    for staff_id, role, email, name in [*accounts.staff, former]:
        state = "deactivated" if staff_id == former[0] else "active"
        yield au.StaffMember, {"id": staff_id, "full_name": name, "email": email, "password_hash": password_hash, "state": state, "invited_at": since, "password_set_at": since, "last_login_at": since + timedelta(days=1), "last_active_at": since + timedelta(days=1), "created_at": since, "updated_at": since}
        yield au.StaffRole, {"staff_id": staff_id, "role": role}
