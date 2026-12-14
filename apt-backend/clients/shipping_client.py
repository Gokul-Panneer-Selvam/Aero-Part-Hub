"""Shipping behind a carrier interface (Factory + Strategy): rates, serviceability, booking and tracking.

`RateCardCarrier` is the owner-configurable default: weight slabs, pincode zones and a blocklist stored in `site_settings`. It cannot
book parcels or read tracking, so staff enter the courier and tracking number by hand (`supports_booking = False`).

A courier with an API (DTDC) is one more adapter: implement the `ShippingCarrier` methods and register it with
`ShippingCarrierFactory.register("dtdc", ...)`; nothing else in the order flow changes. The DTDC adapter itself is not written yet:
it needs the contract, credentials and API documentation from DTDC (open decision in the backend requirements).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any, Literal, Protocol

from sqlalchemy.orm import Session

from config import AppConfig
from schemas.catalogue_schema import SiteSetting
from utils.india_util import PIN_RE
from clients.exceptions import CarrierBookingUnavailable, CarrierWebhookUnavailable, InvalidShippingSettings

SETTINGS_KEY = "shipping"
DEFAULT_SETTINGS: dict[str, Any] = {
    "freeShippingThresholdPaise": 500000,
    "defaultWeightGrams": 500,
    "etaDays": {"min": 3, "max": 7},
    "slabs": [{"upToGrams": 500, "paise": 6000}, {"upToGrams": 1000, "paise": 9000}, {"upToGrams": 2000, "paise": 14000}, {"upToGrams": 5000, "paise": 24000}],
    "extraPerKgPaise": 4000,
    "volumetricDivisor": 5000,  # chargeable weight (kg) = max(actual, L*W*H cm / divisor); couriers differ, owner to confirm
    "zoneSurcharges": [],  # [{"label": "North-East", "prefixes": ["78", "79"], "extraPaise": 6000}] added to the weight charge
    "unserviceablePincodePrefixes": [],
    "ownerApproved": False,  # placeholder rates until the owner confirms the DTDC contract (open decision)
}


@dataclass
class Serviceability:
    postal_code: str
    serviceable: bool
    eta_min: int | None = None
    eta_max: int | None = None
    reason: str | None = None


@dataclass
class ShippingQuote:
    carrier: str
    serviceable: bool
    paise: int  # gross, GST included
    free: bool
    eta_min: int | None
    eta_max: int | None
    reason: str | None = None


TrackStatus = Literal["shipped", "in_transit", "out_for_delivery", "delivered", "exception", "rto"]


@dataclass
class TrackEvent:
    """One carrier scan, already translated into our vocabulary by the adapter."""

    awb: str
    status: TrackStatus
    occurred_at: datetime
    location: str = ""
    note: str = ""
    event_id: str | None = None  # the carrier's own id when it has one; used to drop duplicates


@dataclass
class Parcel:
    weight_grams: int
    length_cm: int | None = None
    width_cm: int | None = None
    height_cm: int | None = None


@dataclass
class BookingRequest:
    order_number: str
    kind: Literal["forward", "reverse_pickup"]
    address: dict[str, Any]  # delivery address (forward) or pickup address (reverse)
    parcels: list[Parcel]
    declared_value_paise: int


@dataclass
class Booking:
    awb: str
    tracking_url: str | None = None
    label: bytes | None = None
    label_content_type: str | None = None


class ShippingCarrier(Protocol):
    code: str
    supports_booking: bool

    def check_serviceability(self, postal_code: str) -> Serviceability: ...

    def quote(self, *, weight_grams: int, postal_code: str, subtotal_paise: int) -> ShippingQuote: ...

    def book(self, request: BookingRequest) -> Booking: ...

    def track(self, awb: str) -> list[TrackEvent]: ...

    def parse_webhook(self, raw_body: bytes) -> list[TrackEvent]: ...


IST = timezone(timedelta(hours=5, minutes=30))


def chargeable_weight_grams(actual_grams: int, length_cm: int | None, width_cm: int | None, height_cm: int | None, divisor: int) -> int:
    """Couriers bill the larger of the real and the volumetric weight. Without full dimensions only the real weight is known."""
    if length_cm and width_cm and height_cm and divisor > 0:
        return max(actual_grams, math.ceil(length_cm * width_cm * height_cm * 1000 / divisor))
    return actual_grams


def delivery_window(eta_min: int, eta_max: int, today: date | None = None) -> dict[str, date]:
    """Estimated delivery as calendar dates counted from today in India (not adjusted for holidays or courier cut-off times)."""
    start = today or datetime.now(IST).date()
    return {"from": start + timedelta(days=eta_min), "to": start + timedelta(days=eta_max)}


class ShippingSettingsService:
    def __init__(self, session: Session) -> None:
        self.s = session

    def get(self) -> dict[str, Any]:
        row = self.s.get(SiteSetting, SETTINGS_KEY)
        return {**DEFAULT_SETTINGS, **(row.value if row else {})}

    def save(self, value: dict[str, Any]) -> dict[str, Any]:
        value = self.validate(value)
        row = self.s.get(SiteSetting, SETTINGS_KEY)
        if row:
            row.value = value
        else:
            self.s.add(SiteSetting(key=SETTINGS_KEY, value=value))
        self.s.flush()
        return value

    @staticmethod
    def validate(v: dict[str, Any]) -> dict[str, Any]:
        errs: list[dict] = []
        out = {**DEFAULT_SETTINGS, **v}
        if not isinstance(out["freeShippingThresholdPaise"], int) or out["freeShippingThresholdPaise"] < 0:
            errs.append({"field": "freeShippingThresholdPaise", "code": "INVALID", "message": "Integer paise >= 0 (0 disables free shipping)."})
        slabs = out["slabs"]
        if not isinstance(slabs, list) or not slabs:
            errs.append({"field": "slabs", "code": "REQUIRED", "message": "At least one weight slab."})
        else:
            last = 0
            for i, sl in enumerate(slabs):
                if not (isinstance(sl.get("upToGrams"), int) and sl["upToGrams"] > last and isinstance(sl.get("paise"), int) and sl["paise"] >= 0):
                    errs.append({"field": f"slabs.{i}", "code": "INVALID", "message": "upToGrams must increase; paise >= 0."})
                    break
                last = sl["upToGrams"]
        if not isinstance(out["extraPerKgPaise"], int) or out["extraPerKgPaise"] < 0:
            errs.append({"field": "extraPerKgPaise", "code": "INVALID", "message": "Integer paise >= 0."})
        eta = out["etaDays"]
        if not (isinstance(eta, dict) and isinstance(eta.get("min"), int) and isinstance(eta.get("max"), int) and 0 < eta["min"] <= eta["max"]):
            errs.append({"field": "etaDays", "code": "INVALID", "message": "min <= max, both > 0."})
        if not isinstance(out["defaultWeightGrams"], int) or out["defaultWeightGrams"] <= 0:
            errs.append({"field": "defaultWeightGrams", "code": "INVALID", "message": "Positive integer."})
        if not isinstance(out["volumetricDivisor"], int) or out["volumetricDivisor"] <= 0:
            errs.append({"field": "volumetricDivisor", "code": "INVALID", "message": "Positive integer (5000 is the common courier divisor)."})
        zones = out["zoneSurcharges"]
        if not isinstance(zones, list) or any(
            not (isinstance(z, dict) and isinstance(z.get("label"), str) and z["label"].strip() and isinstance(z.get("extraPaise"), int) and z["extraPaise"] >= 0
                 and isinstance(z.get("prefixes"), list) and z["prefixes"] and all(isinstance(p, str) and p.isdigit() and 1 <= len(p) <= 6 for p in z["prefixes"]))
            for z in zones
        ):
            errs.append({"field": "zoneSurcharges", "code": "INVALID", "message": "Each zone needs a label, 1-6 digit prefixes and extraPaise >= 0."})
        pre = out["unserviceablePincodePrefixes"]
        if not isinstance(pre, list) or any(not (isinstance(p, str) and p.isdigit() and 1 <= len(p) <= 6) for p in pre):
            errs.append({"field": "unserviceablePincodePrefixes", "code": "INVALID", "message": "List of 1-6 digit prefixes."})
        if errs:
            raise InvalidShippingSettings(details=errs)
        out["ownerApproved"] = bool(out.get("ownerApproved"))
        return out


class RateCardCarrier:
    code = "ratecard"
    supports_booking = False

    def __init__(self, settings: dict[str, Any]) -> None:
        self.cfg = settings

    def check_serviceability(self, postal_code: str) -> Serviceability:
        pin = (postal_code or "").strip()
        eta = self.cfg["etaDays"]
        if not PIN_RE.match(pin):
            return Serviceability(pin, False, reason="INVALID_PINCODE")
        if any(pin.startswith(p) for p in self.cfg["unserviceablePincodePrefixes"]):
            return Serviceability(pin, False, reason="NOT_SERVICEABLE")
        return Serviceability(pin, True, eta["min"], eta["max"])

    def quote(self, *, weight_grams: int, postal_code: str, subtotal_paise: int) -> ShippingQuote:
        svc = self.check_serviceability(postal_code)
        if not svc.serviceable:
            return ShippingQuote(self.code, False, 0, False, None, None, svc.reason)
        threshold = self.cfg["freeShippingThresholdPaise"]
        if threshold > 0 and subtotal_paise >= threshold:
            return ShippingQuote(self.code, True, 0, True, svc.eta_min, svc.eta_max)
        w = max(weight_grams, 1)
        slabs = self.cfg["slabs"]
        base = None
        for sl in slabs:
            if w <= sl["upToGrams"]:
                base = sl["paise"]
                break
        if base is None:
            top = slabs[-1]
            base = top["paise"] + math.ceil((w - top["upToGrams"]) / 1000) * self.cfg["extraPerKgPaise"]
        zone = next((z for z in self.cfg["zoneSurcharges"] if any(postal_code.strip().startswith(p) for p in z["prefixes"])), None)
        return ShippingQuote(self.code, True, base + (zone["extraPaise"] if zone else 0), False, svc.eta_min, svc.eta_max)

    def book(self, request: BookingRequest) -> Booking:
        raise CarrierBookingUnavailable()

    def track(self, awb: str) -> list[TrackEvent]:
        raise CarrierBookingUnavailable()

    def parse_webhook(self, raw_body: bytes) -> list[TrackEvent]:
        raise CarrierWebhookUnavailable()


class ShippingCarrierFactory:
    """Chooses the carrier from configuration. M07 registers the live DTDC adapter here."""

    _registry = {"ratecard": lambda session: RateCardCarrier(ShippingSettingsService(session).get())}

    @classmethod
    def create(cls, session: Session) -> ShippingCarrier:
        key = AppConfig.get().shipping_provider.lower()
        if key not in cls._registry:
            raise RuntimeError(f"Unknown SHIPPING_PROVIDER '{key}'. Available: {', '.join(cls._registry)}.")
        return cls._registry[key](session)

    @classmethod
    def register(cls, key: str, creator) -> None:
        cls._registry[key] = creator
