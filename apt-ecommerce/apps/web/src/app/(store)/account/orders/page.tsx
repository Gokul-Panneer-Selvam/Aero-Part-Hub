import type { Metadata } from "next";
import { OrdersPage } from "@/features/orders/OrdersPage";

export const metadata: Metadata = { title: "Orders & tracking" };

export default function Page() {
  return <OrdersPage />;
}
