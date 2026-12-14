"""Activity around the catalogue and orders: wishlists, carts and abandoned carts, quotes, support tickets, restocking,
low-stock alerts and the stock ledger."""
from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from schemas import catalogue_schema as cs, commerce_schema as co
from schemas.auth_schema import WishlistItem
from schemas.inventory_schema import BackInStockSubscription, IncomingPurchase, StockAlert
from schemas.support_schema import SupportTicket, TicketNote

from seed.generator.commerce import REFERENCE_BASE, Context, Totals
from seed.generator.config import sid
from seed.generator.people_fixtures import TICKET_TOPICS


def _scaled(ctx: Context, share: float, least: int = 3) -> int:
    return max(least, int(ctx.cfg.profile.customers * share))


def shopping_rows(ctx: Context):
    """Wishlists, active carts and abandoned carts. At most one active cart per customer."""
    cfg = ctx.cfg
    on_sale = [p for p in ctx.cat.products if p.publication == "on_sale" and p.available >= 3]
    members = [c for c in ctx.accounts.customers if c.status == "active" and c.persona not in ("new", "noorders") and c.addresses]
    wishers = [ctx.accounts.persona("frequent")] + [c for c in members if c.index % 4 == 1]
    for c in wishers:
        r = cfg.rng(f"wishlist:{c.index}")
        for p in r.sample(on_sale, min(r.randint(1, 6), len(on_sale))):
            yield WishlistItem, {"customer_id": c.id, "product_id": p.id, "added_at": cfg.now - timedelta(days=r.uniform(1, 90))}

    persona = ctx.accounts.persona("abandoned")
    others = [c for c in members if c.persona == ""]
    shoppers = [persona, *others][: _scaled(ctx, 0.1, 4)]
    staff, _name = ctx.accounts.staff_of("order_manager")
    for k, c in enumerate(shoppers):
        r = cfg.rng(f"cart:{c.index}")
        kind = "offered" if c is persona else ("active", "abandoned", "expired")[k % 3]
        idle = {"active": 0.05, "abandoned": 8, "offered": 3, "expired": 40}[kind]
        touched = cfg.now - timedelta(days=idle)
        cart_id = sid("cart", c.index)
        yield co.Cart, {"id": cart_id, "customer_id": c.id, "guest_token_hash": None, "status": "active", "last_activity_at": touched, "created_at": touched - timedelta(minutes=20)}
        value = 0
        for n, p in enumerate(r.sample(on_sale, min(r.randint(1, 3), len(on_sale)))):
            quantity = r.randint(1, 2)
            value += p.price * quantity
            yield co.CartItem, {"id": sid("cart_item", c.index, n), "cart_id": cart_id, "product_id": p.id, "quantity": quantity, "added_at": touched - timedelta(minutes=10 - n)}
        if kind == "active":
            continue
        abandoned_id = sid("abandoned", c.index)
        flagged = touched + timedelta(days=1) if idle > 1 else touched
        yield co.AbandonedCart, {"id": abandoned_id, "cart_id": cart_id, "customer_id": c.id, "state": kind, "value_paise": value, "first_abandoned_at": flagged}
        if kind == "offered":
            off = value // 10
            yield co.CartOffer, {"id": sid("offer", c.index), "abandoned_cart_id": abandoned_id, "discount_type": "percentage", "value": Decimal(10), "discount_paise": off,
                                 "discounted_total_paise": value - off, "state": "sent", "created_by": staff, "expires_at": cfg.now + timedelta(days=3), "created_at": flagged}


def quote_rows(ctx: Context):
    cfg = ctx.cfg
    buyer = ctx.accounts.persona("business")
    on_sale = [p for p in ctx.cat.products if p.publication == "on_sale"]
    staff, _name = ctx.accounts.staff_of("order_manager")
    for i in range(_scaled(ctx, 0.05)):
        r = cfg.rng(f"quote:{i}")
        status = ("new", "quoted", "closed")[i % 3]
        created = cfg.now - timedelta(days=r.uniform(0.5, 60))
        items = r.sample(on_sale, min(r.randint(1, 3), len(on_sale)))
        quantities = [r.randrange(10, 200, 5) for _ in items]
        qid = sid("quote", i)
        yield co.QuoteRequest, {
            "id": qid, "reference": f"BQ-{REFERENCE_BASE + i}", "customer_id": buyer.id, "company": "Sample Robotics Works", "contact_name": buyer.name, "phone": buyer.phone,
            "email": buyer.email, "gstin": buyer.gstin, "product_id": items[0].id, "product_name": items[0].name, "custom_build": False, "quantity": sum(quantities),
            "timeline": r.choice(("within_2_weeks", "within_1_month", "within_3_months", "flexible")), "delivery_location": buyer.addresses[0].city, "notes": "Sample bulk enquiry.",
            "status": status, "created_at": created,
        }
        for n, (p, q) in enumerate(zip(items, quantities)):
            yield co.QuoteItem, {"id": sid("quoteitem", i, n), "quote_id": qid, "product_id": p.id, "product_name": p.name, "custom_build": False, "quantity": q, "sort_order": n}
        if status != "new":
            yield co.QuoteResponse, {"quote_id": qid, "unit_price_paise": items[0].price * 92 // 100, "quantity": sum(quantities), "valid_until": cfg.reference_date + timedelta(days=15),
                                     "terms": "Sample terms: GST included, dispatch in 7 working days.", "responded_by": staff, "responded_at": created + (cfg.now - created) / 2}


def ticket_rows(ctx: Context):
    cfg = ctx.cfg
    members = [c for c in ctx.accounts.customers if c.status == "active" and c.persona != "new"]
    support, support_name = ctx.accounts.staff_of("support")
    for i in range(_scaled(ctx, 0.06, 4)):
        r = cfg.rng(f"ticket:{i}")
        category, subject, message = TICKET_TOPICS[i % len(TICKET_TOPICS)]
        customer = r.choice(members)
        created = cfg.now - timedelta(days=r.uniform(0.2, 90))
        resolved = i % 2 == 1
        done = created + (cfg.now - created) / 3
        tid = sid("ticket", i)
        yield SupportTicket, {
            "id": tid, "reference": f"TKT-{REFERENCE_BASE + i}", "customer_id": customer.id, "source": "assistant", "category": category, "subject": subject, "message": message,
            "status": "resolved" if resolved else "new", "assigned_to": support if resolved else None, "assigned_name": support_name if resolved else None,
            "resolution_note": "Answered by e-mail (sample)." if resolved else None, "resolved_by": support if resolved else None, "resolved_by_name": support_name if resolved else None,
            "resolved_at": done if resolved else None, "created_at": created,
        }
        if resolved:
            yield TicketNote, {"id": sid("ticket_note", i), "ticket_id": tid, "staff_id": support, "staff_name": support_name, "kind": "resolution", "body": "Answered by e-mail (sample).", "created_at": done}


def restock_rows(ctx: Context, totals: Totals):
    """Purchases on order and received, low-stock alerts, and back-in-stock requests. Received purchases add a stock movement."""
    cfg = ctx.cfg
    inventory, _name = ctx.accounts.staff_of("inventory_manager")
    on_sale = [p for p in ctx.cat.products if p.publication == "on_sale" and not p.pre_order]
    received = [p for p in on_sale if p.available >= 20][: max(2, len(on_sale) // 50)]
    for p in received:
        when = cfg.now - timedelta(days=12)
        yield IncomingPurchase, {"id": sid("incoming", "received", p.index), "product_id": p.id, "quantity": 10, "expected_on": when.date(), "reference": f"SD-PO-{p.index:05d}",
                                 "supplier": "Sample Supplier", "status": "received", "received_quantity": 10, "received_at": when, "created_by": inventory, "created_at": when - timedelta(days=14)}
        totals.moves[p.index].append((when, 10, "receipt", inventory, f"SD-PO-{p.index:05d}"))
    low = [p for p in on_sale if p.available <= p.threshold]
    for n, p in enumerate(low):
        ordered = n % 2 == 1
        opened = cfg.now - timedelta(days=2)
        incoming = sid("incoming", "open", p.index) if ordered else None
        if ordered:
            yield IncomingPurchase, {"id": incoming, "product_id": p.id, "quantity": 50, "expected_on": cfg.reference_date + timedelta(days=9), "reference": f"SD-PO-{p.index:05d}",
                                     "supplier": "Sample Supplier", "status": "ordered", "alert_id": sid("stock_alert", p.index), "created_by": inventory, "created_at": opened}
        yield StockAlert, {"id": sid("stock_alert", p.index), "product_id": p.id, "state": "ordered" if ordered else "action_needed", "available_at_open": p.available,
                           "threshold_at_open": p.threshold, "incoming_id": incoming, "opened_at": opened}
    waiting = [c for c in ctx.accounts.customers if c.status == "active"][:3]
    for p in (p for p in on_sale if p.available == 0):
        for c in waiting:
            yield BackInStockSubscription, {"id": sid("subscription", p.index, c.index), "product_id": p.id, "email": c.email, "created_at": cfg.now - timedelta(days=4)}


def stock_on_hand(rec, totals: Totals) -> int:
    return rec.available + totals.reserved.get(rec.index, 0)


def ledger_rows(ctx: Context, totals: Totals):
    """An opening receipt large enough for everything shipped since, then each movement with its running balance."""
    cfg = ctx.cfg
    inventory, _name = ctx.accounts.staff_of("inventory_manager")
    for rec in ctx.cat.products:
        moves = sorted(totals.moves.get(rec.index, []), key=lambda m: (m[0], m[4]))
        balance = stock_on_hand(rec, totals) - sum(m[1] for m in moves)
        if balance:
            yield cs.StockLedger, {"id": sid("ledger", rec.index, "opening"), "product_id": rec.id, "type": "receipt", "delta": balance, "balance_after": balance, "reason": "opening_stock",
                                   "note": "seed", "actor_type": "system", "actor_id": None, "at": cfg.window_start - timedelta(days=50)}
        for k, (at, delta, kind, actor, note) in enumerate(moves):
            balance += delta
            yield cs.StockLedger, {"id": sid("ledger", rec.index, k), "product_id": rec.id, "type": kind, "delta": delta, "balance_after": balance, "reason": kind, "note": note,
                                   "actor_type": "staff", "actor_id": actor if actor != inventory else inventory, "at": at}
