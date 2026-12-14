import { OrderDetail } from "@/features/Orders";

type Props = { params: Promise<{ id: string }> };

export default async function Page({ params }: Props) {
  const { id } = await params;
  return <OrderDetail orderId={decodeURIComponent(id)} />;
}
