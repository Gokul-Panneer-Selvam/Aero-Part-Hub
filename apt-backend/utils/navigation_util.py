"""Admin sections visible per permission set (FR-086). Same ten groups as the admin front end (ADMIN_GROUPS).

The server also enforces permissions on every endpoint; this list only tells the UI which menus to render.
"""
from __future__ import annotations

ADMIN_SECTIONS: list[tuple[str, str, str]] = [
    # key, label, permission required to see it
    ("storefront", "Storefront", "storefront.draft.write"),
    ("dashboard", "Dashboard", "dashboard.read"),
    ("catalogue", "Catalogue", "catalog.write"),
    ("inventory", "Inventory", "inventory.read"),
    ("orders", "Orders", "orders.read"),
    ("customers", "Customers", "customers.read"),
    ("b2b", "B2B", "quotes.read"),
    ("marketing", "Marketing", "marketing.write"),
    ("support", "Support", "tickets.read"),
    ("staff", "Staff & settings", "staff.manage"),
]


def sections_for(permissions: frozenset[str] | set[str]) -> list[dict[str, str]]:
    return [{"key": k, "label": label} for k, label, perm in ADMIN_SECTIONS if perm in permissions]
