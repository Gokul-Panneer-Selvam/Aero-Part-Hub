"""Role → permission matrix (docs/api/README.md §Authorization). Owner/Admin is standalone and holds everything."""
from __future__ import annotations

OWNER_ADMIN = "owner_admin"
INVENTORY_MANAGER = "inventory_manager"
ORDER_MANAGER = "order_manager"
SUPPORT = "support"

ALL_PERMISSIONS: frozenset[str] = frozenset(
    {
        "dashboard.read", "sales_insights.read", "gst_reports.read",
        "catalog.read", "catalog.write", "catalog.publish", "category.write", "brand.write",
        "storefront.draft.write", "storefront.apply",
        "inventory.read", "inventory.stock.write", "inventory.incoming.write", "inventory.demand.read",
        "orders.read", "orders.manage", "shipments.manage", "replacements.review",
        "customers.read", "quotes.read", "quotes.respond",
        "marketing.write", "cart_recovery.offer",
        "tickets.read", "tickets.resolve", "tickets.reopen", "chat_logs.export", "notifications.manage",
        "staff.manage", "staff_activity.read", "policies.write", "privacy.manage",
        "reviews.moderate", "knowledge_sync.manage", "settings.write",
    }
)

_ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    OWNER_ADMIN: ALL_PERMISSIONS,
    INVENTORY_MANAGER: frozenset(
        {
            "catalog.read", "storefront.draft.write", "storefront.apply",
            "inventory.read", "inventory.stock.write", "inventory.incoming.write", "inventory.demand.read",
            "quotes.read", "quotes.respond",
        }
    ),
    ORDER_MANAGER: frozenset({"orders.read", "orders.manage", "shipments.manage", "replacements.review"}),
    SUPPORT: frozenset({"tickets.read", "tickets.resolve"}),
}


def permissions_for(roles: list[str]) -> frozenset[str]:
    """Effective permissions are the union of the roles' permissions (default deny for unknown roles)."""
    result: set[str] = set()
    for role in roles:
        result |= _ROLE_PERMISSIONS.get(role, frozenset())
    return frozenset(result)
