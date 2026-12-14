import type { Metadata } from "next";
import { OrderDetailPage } from "@/features/orders/OrderDetailPage";

export const metadata: Metadata = { title: "Order details" };

type Props = { params: Promise<{ id: string }> };

export default async function Page({ params }: Props) {
  const { id } = await params;
  return <OrderDetailPage orderId={decodeURIComponent(id)} />;
}
