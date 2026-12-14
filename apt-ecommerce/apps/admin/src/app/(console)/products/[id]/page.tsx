import { ProductDetail } from "@/features/Products";

type Props = { params: Promise<{ id: string }> };

export default async function Page({ params }: Props) {
  const { id } = await params;
  return <ProductDetail productId={decodeURIComponent(id)} />;
}
