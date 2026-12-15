"""Customer emails for order and replacement milestones (FR-044). Queued in the same transaction, sent after commit."""
from __future__ import annotations

from config import AppConfig
from clients.db_client import UnitOfWork
from schemas.commerce_schema import Order
from schemas.order_schema import ReplacementRequest, Shipment
from modules.mobile.mobile_deeplink_util import app_order_path, deep_link
from modules.notification.notification_service import NotificationService
from modules.order.order_repo import OrderRepo

PUSH = {
    "order_confirmed": ("Order confirmed", "Your order {n} is confirmed."),
    "order_shipped": ("Your order is on its way", "Order {n} has been shipped."),
    "order_out_for_delivery": ("Out for delivery", "Order {n} is out for delivery today."),
    "order_delivered": ("Delivered", "Order {n} has been delivered."),
    "order_cancelled": ("Order cancelled", "Order {n} was cancelled."),
}


def _url(order: Order) -> str:
    return f"{AppConfig.get().store_base_url.rstrip('/')}/account/orders/{order.order_number}"


def order_email(uow: UnitOfWork, template: str, order: Order, shipment: Shipment | None = None, **extra) -> None:
    repo = OrderRepo(uow.session)
    customer = repo.get_customer(order.customer_id)
    params = {"name": customer.full_name, "orderNumber": order.order_number, "total": f"Rs. {order.total_paise / 100:,.2f}", "url": _url(order), **extra}
    if shipment is not None:
        params.update(
            carrier=shipment.carrier,
            carrierName=shipment.carrier_name or shipment.carrier.upper(),
            awb=shipment.awb,
            trackingUrl=shipment.tracking_url or "",
            dispatchDate=shipment.dispatch_date.strftime("%d %b %Y") if shipment.dispatch_date else "",
            expectedDelivery=shipment.expected_delivery_date.strftime("%d %b %Y") if shipment.expected_delivery_date else "",
            remarks=shipment.remarks or "",
        )
    if template == "order_confirmed":
        from clients.shipping_client import ShippingSettingsService, delivery_window

        eta = ShippingSettingsService(uow.session).get()["etaDays"]
        window = delivery_window(eta["min"], eta["max"])
        params["items"] = [{"name": n, "quantity": q} for n, q in repo.line_item_names(order.id)]
        params["delivery"] = f"{window['from'].strftime('%d %b %Y')} to {window['to'].strftime('%d %b %Y')}"
    notify = NotificationService(uow.session, uow)
    notify.enqueue_email(template, customer.email, params)
    if template in PUSH and notify.has_device("customer", customer.id):  # FR-089: the same news on the customer's phone, opening the order
        title, body = PUSH[template]
        notify.enqueue_push("customer", customer.id, title, body.format(n=order.order_number), _url(order), deep_link=deep_link(app_order_path(order.order_number)))


def replacement_email(uow: UnitOfWork, request: ReplacementRequest, message: str) -> None:
    customer = OrderRepo(uow.session).get_customer(request.customer_id)
    NotificationService(uow.session, uow).enqueue_email(
        "replacement_update", customer.email,
        {"name": customer.full_name, "reference": request.reference, "status": request.status.replace("_", " "), "message": message},
    )
