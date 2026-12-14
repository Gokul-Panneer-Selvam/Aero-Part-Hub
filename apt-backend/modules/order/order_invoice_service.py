"""GST invoices (FR-041): one per sale order, consecutive numbers per financial year, immutable snapshot, PDF.

Everything printed comes from the snapshot taken at issue time (order and line snapshots plus seller settings), never
from the live catalogue. A tax professional still has to approve the wording and tax treatment before production.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from config import AppConfig
from utils.id_util import new_id
from schemas.commerce_schema import Order, OrderLine
from schemas.order_schema import Invoice
from modules.order.order_repo import OrderRepo
from modules.order.order_pdf_util import render_pdf, wrap
from modules.order.order_exceptions import InvoiceNotAllowed, InvoiceNotIssued

IST = timezone(timedelta(hours=5, minutes=30))


def ist_today() -> date:
    """Today's date in India, whatever the server's own clock zone is."""
    return datetime.now(IST).date()
MAX_NUMBER_LENGTH = 16  # GST rules limit an invoice number to 16 characters


def financial_year(at: datetime) -> str:
    """Indian financial year (April-March) in IST, e.g. "26-27"."""
    local = at.astimezone(IST)
    start = local.year if local.month >= 4 else local.year - 1
    return f"{start % 100:02d}-{(start + 1) % 100:02d}"


class InvoiceService:
    def __init__(self, session: Session) -> None:
        self.s = session
        self.repo = OrderRepo(session)

    def find(self, order_id: str) -> Invoice | None:
        return self.repo.invoice_of(order_id)

    def get(self, order_id: str) -> Invoice:
        invoice = self.find(order_id)
        if invoice is None:
            raise InvoiceNotIssued()
        return invoice

    def issue(self, order: Order) -> Invoice:
        """Idempotent. The caller holds the order row lock."""
        existing = self.find(order.id)
        if existing:
            return existing
        if order.kind != "sale" or order.payment_status != "paid" or order.status == "cancelled":
            raise InvoiceNotAllowed("Only paid, active sale orders can be invoiced.")
        cfg = AppConfig.get()
        now = datetime.now(timezone.utc)
        year = financial_year(now)
        seq = self.repo.next_invoice_sequence(year)
        number = f"{cfg.invoice_prefix}/{year}/{seq:06d}"
        if len(number) > MAX_NUMBER_LENGTH:
            raise RuntimeError(f"Invoice number {number!r} is longer than {MAX_NUMBER_LENGTH} characters; shorten INVOICE_PREFIX.")
        snapshot = self._snapshot(order, number, now)
        invoice = Invoice(id=new_id("invoice"), number=number, order_id=order.id, financial_year=year, total_paise=order.total_paise, snapshot=snapshot, issued_at=now)
        self.repo.add_flush(invoice)
        return invoice

    def _snapshot(self, o: Order, number: str, at: datetime) -> dict[str, Any]:
        cfg = AppConfig.get()
        rows = self.repo.lines(o.id)
        lines = [
            {"description": l.name, "sku": l.sku, "hsn": l.hsn, "quantity": l.quantity, "unitPaise": l.unit_paise, "discountPaise": l.discount_paise, "gstRatePercent": float(l.gst_rate_percent),
             "taxablePaise": l.taxable_paise, "cgstPaise": l.cgst_paise, "sgstPaise": l.sgst_paise, "igstPaise": l.igst_paise,
             "totalPaise": l.taxable_paise + l.cgst_paise + l.sgst_paise + l.igst_paise}
            for l in rows
        ]
        if o.shipping_paise:
            # freight tax is whatever the order total carries beyond its item lines, so the invoice reconciles exactly
            cgst, sgst, igst = (getattr(o, k) - sum(getattr(l, k) for l in rows) for k in ("cgst_paise", "sgst_paise", "igst_paise"))
            taxable = o.shipping_taxable_paise
            lines.append({"description": "Shipping and handling", "sku": None, "hsn": None, "quantity": 1, "unitPaise": o.shipping_paise, "discountPaise": 0,
                          "gstRatePercent": cfg.shipping_gst_rate_percent, "taxablePaise": taxable, "cgstPaise": cgst, "sgstPaise": sgst, "igstPaise": igst,
                          "totalPaise": taxable + cgst + sgst + igst})
        customer = self.repo.get_customer(o.customer_id)
        return {
            "number": number, "issuedAt": at.isoformat(), "orderNumber": o.order_number, "orderedAt": o.placed_at.isoformat(),
            "seller": {"name": cfg.seller_name, "gstin": cfg.seller_gstin, "address": cfg.seller_address, "stateCode": cfg.seller_state_code},
            "buyer": {"name": o.billing_address.get("recipient") or customer.full_name, "email": customer.email, "gstin": o.gstin},
            "billingAddress": o.billing_address, "shippingAddress": o.shipping_address,
            "placeOfSupply": {"stateCode": o.shipping_address.get("stateCode"), "state": o.shipping_address.get("state")}, "supply": o.supply_type,
            "lines": lines,
            "totals": {"discountPaise": o.discount_paise, "taxablePaise": sum(l["taxablePaise"] for l in lines), "cgstPaise": o.cgst_paise, "sgstPaise": o.sgst_paise,
                       "igstPaise": o.igst_paise, "taxPaise": o.tax_paise, "totalPaise": o.total_paise},
        }


def _money(paise: int) -> str:
    return f"{paise / 100:,.2f}"


def _address(a: dict) -> str:
    parts = [a.get("recipient"), a.get("line1"), a.get("line2"), a.get("city"), a.get("state"), a.get("postalCode")]
    return ", ".join(p for p in parts if p)


def _local_date(iso: str) -> str:
    return datetime.fromisoformat(iso).astimezone(IST).strftime("%d-%m-%Y")


def invoice_pdf(snap: dict[str, Any]) -> bytes:
    seller, buyer, totals = snap["seller"], snap["buyer"], snap["totals"]
    out = ["TAX INVOICE", ""]
    out += [f"Invoice no: {snap['number']}    Date: {_local_date(snap['issuedAt'])}    Order: {snap['orderNumber']} ({_local_date(snap['orderedAt'])})", ""]
    out += wrap(f"Seller: {seller['name']}, {seller['address'] or '(address not configured)'}")
    out += [f"Seller GSTIN: {seller['gstin'] or '(not configured)'}    State code: {seller['stateCode']}", ""]
    out += wrap(f"Bill to: {_address(snap['billingAddress'])}")
    out += [f"Buyer GSTIN: {buyer['gstin'] or 'Unregistered'}"]
    out += wrap(f"Ship to: {_address(snap['shippingAddress'])}")
    out += [f"Place of supply: {snap['placeOfSupply']['state']} ({snap['placeOfSupply']['stateCode']})    {'Intra-state' if snap['supply'] == 'intra_state' else 'Inter-state'}", ""]
    row = "{:<46} {:<8} {:>4} {:>12} {:>5} {:>10} {:>10} {:>10} {:>12}"
    header = row.format("Description", "HSN", "Qty", "Taxable", "GST%", "CGST", "SGST", "IGST", "Total")
    out += [header, "-" * len(header)]
    for line in snap["lines"]:
        name = wrap(line["description"], 46)
        out.append(row.format(name[0], line["hsn"] or "-", line["quantity"], _money(line["taxablePaise"]), f"{line['gstRatePercent']:g}", _money(line["cgstPaise"]),
                              _money(line["sgstPaise"]), _money(line["igstPaise"]), _money(line["totalPaise"])))
        out += name[1:]
    out += ["-" * len(header), row.format("Total (Rs.)", "", "", _money(totals["taxablePaise"]), "", _money(totals["cgstPaise"]), _money(totals["sgstPaise"]), _money(totals["igstPaise"]), _money(totals["totalPaise"]))]
    if totals["discountPaise"]:
        out.append(f"Discount already applied to the lines above: Rs. {_money(totals['discountPaise'])}")
    out += ["", f"Invoice total: Rs. {_money(totals['totalPaise'])}", "", "This is a computer-generated invoice."]
    return render_pdf(out)


def packing_slip_pdf(order: Order, lines: list[OrderLine]) -> bytes:
    out = ["PACKING SLIP", "", f"Order: {order.order_number}" + ("    (replacement - no payment)" if order.kind == "replacement" else ""), ""]
    out += wrap(f"Ship to: {_address(order.shipping_address)}")
    out += [f"Phone: {order.shipping_address.get('phone', '')}", ""]
    row = "{:<28} {:<90} {:>5}"
    out += [row.format("SKU", "Item", "Qty"), "-" * 125]
    for line in lines:
        name = wrap(line.name, 90)
        out.append(row.format(line.sku[:28], name[0], line.quantity))
        out += [row.format("", extra, "") for extra in name[1:]]
    out += ["-" * 125, f"Units: {sum(l.quantity for l in lines)}    Packed weight (g): {sum(l.weight_grams * l.quantity for l in lines)}"]
    return render_pdf(out)
