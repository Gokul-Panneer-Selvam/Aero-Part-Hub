"""Links that open the right screen: `aeroparthub://orders/ZP-100001` in the app, the same path on the storefront for the web and for phones without the app."""
from __future__ import annotations

from config import AppConfig


def web_link(path: str) -> str:
    return f"{AppConfig.get().store_base_url.rstrip('/')}/{path.lstrip('/')}"


def deep_link(path: str) -> str:
    return f"{AppConfig.get().app_scheme}://{path.lstrip('/')}"


def app_order_path(order_number: str) -> str:
    return f"orders/{order_number}"
