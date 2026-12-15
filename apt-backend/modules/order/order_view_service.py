"""Read models: order lists and details for customers and staff, tracking, replacement requests and reorder preview."""
from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from schemas.commerce_schema import Order
from schemas.order_schema import ReplacementRequest, Shipment
from modules.catalogue import catalogue_repo as catalogue_queries
from modules.checkout.checkout_cart_service import max_sellable
from modules.order.order_dto import AdminOrderDetailOut, MyTrackingOut, OrderDetailOut, ReorderPreviewOut
from modules.order.order_invoice_service import InvoiceService
from modules.order.order_repo import OrderRepo
from modules.order.order_replacement_service import line_eligibility
from modules.order.order_service import order_lines
from modules.order.order_workflow_service import allowed_transitions


class OrderViews:
    def __init__(self, session: Session) -> None:
        self.s = session
        self.repo = OrderRepo(session)

    # ── shipments ────────────────────────────────────────────────────────────
    def shipment(self, sh: Shipment, *, staff: bool = False) -> dict[str, Any]:
        events = self.repo.shipment_events(sh.id)
        return {
            "id": sh.id, "kind": sh.kind, "carrier": sh.carrier, "carrierName": sh.carrier_name or sh.carrier,
            "awb": sh.awb, "trackingUrl": sh.tracking_url,
            "dispatchDate": sh.dispatch_date.isoformat() if sh.dispatch_date else None,
            "expectedDeliveryDate": sh.expected_delivery_date.isoformat() if sh.expected_delivery_date else None,
            "status": sh.status, "createdAt": sh.created_at,
            **({"remarks": sh.remarks, "lastNotifiedAt": sh.last_notified_at} if staff else {}),
            # event notes are internal: only staff receive them
            "events": [{"status": e.status, "location": e.location, "at": e.occurred_at, "source": e.source, **({"note": e.note} if staff else {})} for e in events],
        }

    def shipments(self, order_id: str, kind: str | None = None, *, staff: bool = False) -> list[dict[str, Any]]:
        return [self.shipment(sh, staff=staff) for sh in self.repo.shipments(order_id, kind)]

    def _tracking_summary(self, order_ids: list[str]) -> dict[str, dict]:
        rows = self.repo.forward_shipments_for(order_ids)
        return {
            r.order_id: {
                "carrier": r.carrier, "carrierName": r.carrier_name or r.carrier, "awb": r.awb,
                "status": r.status, "trackingUrl": r.tracking_url,
                "dispatchDate": r.dispatch_date.isoformat() if r.dispatch_date else None,
                "expectedDeliveryDate": r.expected_delivery_date.isoformat() if r.expected_delivery_date else None,
            }
            for r in rows
        }

    def tracking(self, order: Order) -> MyTrackingOut:
        forward = self.shipments(order.id, "forward")
        return MyTrackingOut.of({"orderNumber": order.order_number, "status": order.status, "shipment": forward[0] if forward else None, "timeline": self.timeline(order.id)})

    def timeline(self, order_id: str, *, staff: bool = False) -> list[dict[str, Any]]:
        rows = self.repo.timeline(order_id)
        if staff:
            return [{"id": e.id, "from": e.from_status, "to": e.to_status, "actor": {"type": e.actor_type, "id": e.actor_id, "name": e.actor_name}, "note": e.note, "at": e.at} for e in rows]
        # customers see the milestones, not internal notes or staff names; a cancellation shows its reason
        return [{"status": e.to_status, "at": e.at, "note": e.note if e.to_status == "cancelled" else ""} for e in rows]

    # ── lists ────────────────────────────────────────────────────────────────
    def summaries(self, orders: list[Order]) -> list[dict[str, Any]]:
        ids = [o.id for o in orders]
        lines = self.repo.lines_for(ids)
        tracking = self._tracking_summary(ids)
        invoices = self.repo.invoice_numbers(ids)
        out = []
        for o in orders:
            items = lines.get(o.id, [])
            more = f" + {len(items) - 1} more" if len(items) > 1 else ""
            out.append({
                "id": o.id, "orderNumber": o.order_number, "kind": o.kind, "status": o.status, "paymentStatus": o.payment_status, "placedAt": o.placed_at, "totalPaise": o.total_paise,
                "itemCount": sum(l.quantity for l in items), "b2b": o.is_b2b, "channel": o.channel, "hasPreOrder": o.has_preorder, "thumbnail": items[0].image_url if items else None,
                "headline": (items[0].name + more) if items else "", "tracking": tracking.get(o.id), "invoiceNumber": invoices.get(o.id),
                "lines": [{"id": l.id, "productId": l.product_id, "name": l.name, "quantity": l.quantity, "unitPaise": l.unit_paise, "linePaise": l.line_paise} for l in items],
            })
        return out

    def customer_list(self, customer_id: str, *, status: str | None, start: date | None, end: date | None, q: str | None, limit: int, offset: int) -> tuple[list[dict], int]:
        rows = self.repo.customer_orders(customer_id, status=status, start=start, end=end, q=q, limit=limit, offset=offset)
        return self.summaries(rows[:limit]), len(rows)

    def admin_list(
        self, *, statuses: list[str], shipment_statuses: list[str], payment_status: str | None, b2b: bool | None, kind: str | None, customer_id: str | None, carrier: str | None, channel: str | None = None,
        start: date | None, end: date | None, q: str | None, limit: int, offset: int,
    ) -> tuple[list[dict], int, int]:
        rows, total = self.repo.admin_orders(
            statuses=statuses, shipment_statuses=shipment_statuses, payment_status=payment_status, b2b=b2b, kind=kind, customer_id=customer_id, carrier=carrier, channel=channel,
            start=start, end=end, q=q, limit=limit, offset=offset,
        )
        orders = [r[0] for r in rows[:limit]]
        people = {r[0].id: r[1] for r in rows[:limit]}
        out = self.summaries(orders)
        for item, order in zip(out, orders):
            c = people[order.id]
            item["customer"] = {"id": c.id, "fullName": c.full_name, "email": c.email}
            item["allowedTransitions"] = allowed_transitions(order)
        return out, len(rows), total

    # ── detail ───────────────────────────────────────────────────────────────
    def _base_detail(self, o: Order) -> dict[str, Any]:
        summary = self.summaries([o])[0]
        lines = []
        for l in order_lines(self.s, o.id):
            lines.append({
                "id": l.id, "productId": l.product_id, "sku": l.sku, "name": l.name, "specSnapshot": l.spec_snapshot, "image": l.image_url, "quantity": l.quantity, "unitPaise": l.unit_paise,
                "discountPaise": l.discount_paise, "taxablePaise": l.taxable_paise, "cgstPaise": l.cgst_paise, "sgstPaise": l.sgst_paise, "igstPaise": l.igst_paise, "linePaise": l.line_paise,
                "preOrder": l.pre_order, "expectedAvailableOn": l.expected_on, **line_eligibility(self.s, o, l),
            })
        invoice = InvoiceService(self.s).find(o.id)
        replaced = self.repo.get_order(o.replaces_order_id) if o.replaces_order_id else None
        return {
            **summary, "lines": lines, "supply": o.supply_type, "coupon": o.coupon_code, "gstin": o.gstin, "shippingAddress": o.shipping_address, "billingAddress": o.billing_address,
            "totals": {"subtotalPaise": o.subtotal_paise, "discountPaise": o.discount_paise, "shippingPaise": o.shipping_paise, "taxPaise": o.tax_paise, "totalPaise": o.total_paise,
                       "taxablePaise": o.taxable_paise, "cgstPaise": o.cgst_paise, "sgstPaise": o.sgst_paise, "igstPaise": o.igst_paise},
            "paymentDeadline": o.payment_deadline if o.payment_status == "pending" else None, "payment": self.latest_payment(o), "cancelReason": o.cancel_reason, "deliveredAt": o.delivered_at,
            "replacesOrderNumber": replaced.order_number if replaced else None,
            "invoice": {"number": invoice.number, "issuedAt": invoice.issued_at} if invoice else None,
        }

    def latest_payment(self, o: Order) -> dict[str, Any] | None:
        from modules.payment.payment_service import payment_view

        latest = self.repo.latest_payment(o.id)
        if latest is None:
            return None
        view = payment_view(latest, o)
        return {k: view[k] for k in ("id", "status", "method", "attempt", "amountPaise", "failureMessage", "retryUntil", "paidAt")}

    def customer_detail(self, o: Order) -> OrderDetailOut:
        view = self._base_detail(o)
        if view["invoice"]:
            view["invoice"]["downloadUrl"] = f"/api/v1/me/orders/{o.order_number}/invoice"
        view.update(
            shipments=self.shipments(o.id), timeline=self.timeline(o.id), replacementRequests=self.replacements_for(o.id),
            canCancel=o.status == "placed" and o.payment_status == "pending",
        )
        return OrderDetailOut.of(view)

    def admin_detail(self, o: Order) -> AdminOrderDetailOut:
        from modules.payment.payment_service import payment_view

        view = self._base_detail(o)
        c = self.repo.get_customer(o.customer_id)
        notes = self.repo.notes(o.id)
        view.update(
            customer={"id": c.id, "fullName": c.full_name, "email": c.email, "phone": o.shipping_address.get("phone"), "type": c.account_type},
            shipments=self.shipments(o.id, staff=True), events=self.timeline(o.id, staff=True), replacementRequests=self.replacements_for(o.id, staff=True),
            notes=[{"id": n.id, "author": n.staff_name, "body": n.body, "at": n.created_at} for n in notes],
            payments=[payment_view(p, o, staff=True) for p in self.repo.payments(o.id)],
            allowedTransitions=allowed_transitions(o), channel=o.channel, customerNote=o.notes, version=o.version,
            # no refunds exist in scope: staff settle money taken for a cancelled order outside the system
            paymentReversalPending=o.status == "cancelled" and o.payment_status == "paid",
        )
        return AdminOrderDetailOut.of(view)

    # ── replacements ─────────────────────────────────────────────────────────
    def replacement(self, r: ReplacementRequest, *, staff: bool = False) -> dict[str, Any]:
        order = self.repo.get_order(r.order_id)
        line = self.repo.get_line(r.order_line_id)
        linked = self.repo.get_order(r.replacement_order_id) if r.replacement_order_id else None
        invoice = InvoiceService(self.s).find(order.id)
        evidence = self.repo.evidence_summaries(r.id)
        pickup = self.repo.pickup_of(r.id)
        base = "/api/v1/admin/replacements/evidence" if staff else "/api/v1/me/replacements/evidence"
        view = {
            "id": r.id, "reference": r.reference, "status": r.status, "reason": r.reason, "description": r.description, "quantity": r.quantity, "createdAt": r.created_at, "decidedAt": r.decided_at,
            "orderNumber": order.order_number, "invoiceNumber": invoice.number if invoice else None, "orderLineId": line.id, "productName": line.name, "sku": line.sku,
            "message": r.customer_message, "replacementOrderNumber": linked.order_number if linked else None,
            "evidence": [{"id": e.id, "contentType": e.content_type, "sizeBytes": e.size_bytes, "url": f"{base}/{e.id}"} for e in evidence],
            "reversePickup": self.shipment(pickup, staff=staff) if pickup else None,
        }
        if staff:
            c = self.repo.get_customer(r.customer_id)
            view.update(customer={"id": c.id, "fullName": c.full_name, "email": c.email}, internalNote=r.internal_note, history=r.history, reviewedBy=r.reviewed_by)
        return view

    def replacements_for(self, order_id: str, *, staff: bool = False) -> list[dict[str, Any]]:
        rows = self.repo.replacements_of_order(order_id)
        return [self.replacement(r, staff=staff) for r in rows]

    # ── reorder (FR-045) ─────────────────────────────────────────────────────
    def reorder_preview(self, order: Order) -> ReorderPreviewOut:
        """What buying the same items again would look like today: current price and stock next to the old price."""
        lines = order_lines(self.s, order.id)
        rows = {r["id"]: r for r in catalogue_queries.rows_by_ids(self.s, [l.product_id for l in lines])}
        items = []
        for l in lines:
            row = rows.get(l.product_id)
            item = {"productId": l.product_id, "name": l.name, "image": l.image_url, "requestedQuantity": l.quantity, "previousUnitPaise": l.unit_paise}
            if row is None:
                items.append({**item, "state": "unavailable", "availableQuantity": 0, "currentUnitPaise": None, "priceChanged": False, "preOrder": False})
                continue
            cap, pre_order = max_sellable(row)
            current = int(row["price_paise"])
            state = "out_of_stock" if cap == 0 else "quantity_limited" if cap < l.quantity else "available"
            items.append({**item, "state": state, "availableQuantity": min(cap, l.quantity), "currentUnitPaise": current, "priceChanged": current != l.unit_paise, "preOrder": pre_order})
        return ReorderPreviewOut.of({"orderNumber": order.order_number, "items": items, "hasChanges": any(i["priceChanged"] or i["state"] != "available" for i in items)})
