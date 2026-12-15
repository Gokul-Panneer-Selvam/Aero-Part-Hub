"""Email templates (plain text + minimal HTML). Templates carrying secrets are redacted from the queue after sending."""
from __future__ import annotations

from html import escape

SENSITIVE = {"otp", "password_reset", "staff_invite", "staff_password_reset", "cart_offer"}
MARKETING = {"cart_offer", "broadcast"}  # promotional: consent, suppression and an unsubscribe link apply. Everything else is transactional
MARKETING = {"cart_offer", "broadcast"}  # promotional: consent, suppression and an unsubscribe link apply. Everything else is transactional

_OTP_PURPOSE = {
    "register": "verify your email and create your AeroPartHub account",
    "login": "sign in to AeroPartHub",
    "email_change": "confirm your new email address",
    "google_link": "link your Google account to AeroPartHub",
    "storefront_apply": "publish your storefront changes",
}


def render(template: str, params: dict) -> tuple[str, str, str]:
    """Returns (subject, text, html)."""
    name = params.get("name", "")
    if template == "otp":
        purpose = _OTP_PURPOSE.get(params.get("purpose", ""), "continue")
        minutes = params.get("expiresInMinutes", 5)
        subject = f"Your AeroPartHub verification code: {params['code']}"
        text = f"Use this code to {purpose}:\n\n    {params['code']}\n\nIt expires in {minutes} minutes. If you didn't ask for it, you can ignore this email."
    elif template == "password_reset":
        subject = "Reset your AeroPartHub password"
        text = f"Hi {name},\n\nUse this link to choose a new password (valid for 1 hour):\n{params['url']}\n\nIf you didn't ask for this, ignore this email — your password is unchanged."
    elif template == "staff_invite":
        subject = "Welcome to AeroPartHub — set your password"
        text = (
            f"Hi {name},\n\n{params.get('invitedBy', 'An administrator')} added you to the AeroPartHub admin console "
            f"as: {', '.join(params.get('roles', []))}.\n\nSet your password here (link valid for 72 hours):\n{params['url']}\n\n"
            f"You'll sign in with this email address ({params.get('email', '')}) and your password."
        )
    elif template == "staff_password_reset":
        subject = "Reset your AeroPartHub admin password"
        text = f"Hi {name},\n\nAn administrator started a password reset for your account. Choose a new password here (valid for 1 hour):\n{params['url']}"
    elif template == "privacy_request_received":
        subject = "We received your request to erase your data"
        text = (f"Hi {name},\n\nWe received your request to erase the personal data in your AeroPartHub account. We will complete it by {params['dueOn']}. "
                "Orders, invoices and payment records are kept as the law requires. If you did not make this request, reply to this email.")
    elif template == "privacy_request_staff":
        subject = "Customer data erasure request"
        text = f"{params['email']} asked to erase their account data. It is due by {params['dueOn']}. Open the admin console > Privacy requests."
    elif template == "quote_ack":
        subject = f"We received your bulk quote request {params['reference']}"
        text = f"Hi {name},\n\nThanks for your enquiry. Your reference number is {params['reference']}.\n\n{params.get('summary', '')}\n\n{('Our team replies to bulk quote requests within ' + params['sla'] + '.') if params.get('sla') else 'Our team will reply with a quote shortly.'}"
    elif template == "quote_new":
        subject = f"New bulk quote request {params['reference']}"
        text = f"{params.get('summary', '')}\n\nContact: {params.get('email', '')} / {params.get('phone', '')}\n\nOpen the admin console > Bulk quote requests to respond."
    elif template == "quote_response":
        subject = f"Your AeroPartHub quote {params['reference']}"
        text = (
            f"Hi {name},\n\nHere is your quote for request {params['reference']}:\n\n"
            f"  Unit price: {params['unit']}\n  Quantity: {params['quantity']}\n  Total: {params['total']}\n  Valid until: {params['validUntil']}\n\n{params.get('terms', '')}"
        )
    elif template == "cart_offer":
        subject = "A special offer on the items in your cart"
        items = "".join(f"\n  {i['quantity']} x {i['name']}" for i in params.get("items", []))
        cart = f"\n\nYour cart:{items}\nSee your cart: {params['cartUrl']}" if params.get("cartUrl") else ""
        text = f"Hi {name},\n\nYou left something in your cart. Here is {params['discount']} off, valid until {params['expiresOn']}:\n{params['url']}{cart}\n\nThe offer is tied to your account."
    elif template == "order_confirmed":
        subject = f"Order {params['orderNumber']} confirmed"
        items = "".join(f"\n  {i['quantity']} x {i['name']}" for i in params.get("items", []))
        eta = f"\nEstimated delivery: {params['delivery']}" if params.get("delivery") else ""
        text = f"Hi {name},\n\nThank you. We received your payment for order {params['orderNumber']}.\n\nItems:{items}\nTotal: {params['total']}{eta}\n\nTrack your order: {params['url']}"
    elif template == "order_shipped":
        order_no = params["orderNumber"]
        subject = f"Order {order_no} has been shipped"
        courier_name = params.get("carrierName") or params.get("carrier", "").upper()
        lines = [
            f"Dear {name},",
            f"Your AeroPartHub order #{order_no} has been shipped through {courier_name}.",
            f"Tracking Number: {params['awb']}",
        ]
        if params.get("trackingUrl"):
            lines.append(f"Track Your Order: {params['trackingUrl']}")
        if params.get("expectedDelivery"):
            lines.append(f"Expected Delivery: {params['expectedDelivery']}")
        lines.extend(["Thank you for shopping with AeroPartHub.", "Powering Every Flight Forward"])
        text = "\n".join(lines)
    elif template in ("order_in_transit", "order_out_for_delivery", "order_delivered"):
        headline = {"order_in_transit": "is in transit", "order_out_for_delivery": "is out for delivery", "order_delivered": "has been delivered"}[template]
        subject = f"Order {params['orderNumber']} {headline}"
        courier_name = params.get("carrierName") or params.get("carrier", "").upper()
        tracking = f"\n\nCourier: {courier_name}\nTracking number: {params['awb']}"
        if params.get("trackingUrl"):
            tracking += f"\nTrack: {params['trackingUrl']}"
        text = f"Hi {name},\n\nYour order {params['orderNumber']} {headline}.{tracking}\n\nView your order: {params['url']}"
    elif template == "order_cancelled":
        subject = f"Order {params['orderNumber']} cancelled"
        reason = {"payment_timeout": "payment was not completed in time"}.get(params.get("reason", ""), params.get("reason", ""))
        text = f"Hi {name},\n\nOrder {params['orderNumber']} has been cancelled. Reason: {reason}\n\nIf you have already paid, our support team will contact you.\n\nView your order: {params['url']}"
    elif template == "payment_failed":
        subject = f"Payment for order {params['orderNumber']} did not go through"
        text = f"Hi {name},\n\nYour payment for order {params['orderNumber']} was not completed: {params['reason']}\n\nYou can try again until {params['retryUntil']}. After that the order is cancelled and the items are released.\n\nTry again: {params['url']}"
    elif template == "payment_alert":
        subject = f"Payment needs review: order {params['orderNumber']}"
        reason = {"late_capture": "money was taken after the order was cancelled or expired", "duplicate_payment": "the order had already been paid", "amount_mismatch": "the amount received differs from the order total",
                  "refunded_at_provider": "the payment was refunded at the provider"}.get(params["reason"], params["reason"])
        text = f"Order {params['orderNumber']}: {reason}.\n\nPayment: {params['paymentId']} ({params['providerPaymentId']})\nAmount: {params['amount']}\n\nNo automatic refund exists. Settle it with the customer and Razorpay, then record the outcome as an order note."
    elif template == "replacement_update":
        subject = f"Replacement request {params['reference']}: {params['status']}"
        text = f"Hi {name},\n\n{params['message']}\n\nReference: {params['reference']}"
    elif template == "broadcast":
        subject = params["subject"]
        lines = "".join(f"\n  - {d}" for d in params.get("details", []))
        valid = f"\nValid until: {params['validUntil']}" if params.get("validUntil") else ""
        text = f"Hi {name},\n\n{params['title']}\n\n{params['message']}{lines}{valid}\n\nSee the offer: {params['url']}"
    elif template == "ticket_ack":
        subject = f"We received your request {params['reference']}"
        text = f"Hi {name},\n\nYour support request is {params['reference']}. Our team will follow up with you.\n\nYou can also call us on {params['phone']} and quote this reference."
    elif template == "ticket_new":
        subject = f"New support ticket {params['reference']}"
        text = f"{params['customer']} raised {params['reference']} ({params['category'].replace('_', ' ')}): {params['subject']}\n\nOpen the admin console > Support to read it."
    elif template == "ticket_resolved":
        subject = f"Your support request {params['reference']} is resolved"
        text = f"Hi {name},\n\nWe have marked your support request {params['reference']} as resolved. If you still need help, call us on {params['phone']} or raise a new request."
    elif template == "low_stock_alert":
        subject = f"Low stock: {params['product']} ({params['available']} left)"
        text = f"Hi {name},\n\n{params['product']} (SKU {params['sku']}) has {params['available']} available and its low-stock threshold is {params['threshold']}.\n\nOpen the admin console > Inventory to record stock on order."
    elif template == "back_in_stock":
        subject = f"{params['product']} is back in stock"
        text = f"Good news: {params['product']} is available again.\n\nBuy it here: {params['url']}\n\nWe sent this once because you asked to be told; you will not hear from us about it again."
    elif template == "security_notice":
        subject = params.get("subject", "Security notice")
        text = params.get("message", "")
    else:
        raise ValueError(f"Unknown email template '{template}'")
    if template in MARKETING and params.get("unsubscribeUrl"):
        text += f"\n\n--\nYou are receiving this because you chose to hear about offers from AeroPartHub. Unsubscribe: {params['unsubscribeUrl']}"
    if template == "broadcast":
        return subject, text, _broadcast_html(params)
    html = "<p>" + escape(text).replace("\n\n", "</p><p>").replace("\n", "<br>") + "</p>"
    return subject, text, html


def _broadcast_html(params: dict) -> str:
    """Offer banner, details and a call-to-action button."""
    details = "".join(f"<li>{escape(str(d))}</li>" for d in params.get("details", []))
    valid = f"<p><strong>Valid until {escape(str(params['validUntil']))}</strong></p>" if params.get("validUntil") else ""
    unsub = f'<p style="color:#777;font-size:12px">You are receiving this because you chose to hear about offers from AeroPartHub. <a href="{escape(params["unsubscribeUrl"])}">Unsubscribe</a></p>' if params.get("unsubscribeUrl") else ""
    return (
        f'<div style="font-family:sans-serif;max-width:560px"><div style="background:#0f172a;color:#fff;padding:20px;font-size:22px">{escape(params["title"])}</div>'
        f'<p>Hi {escape(params.get("name", ""))},</p><p>{escape(params["message"])}</p><ul>{details}</ul>{valid}'
        f'<p><a href="{escape(params["url"])}" style="background:#f97316;color:#fff;padding:12px 20px;text-decoration:none;border-radius:4px">See the offer</a></p>{unsub}</div>'
    )
