import type { Metadata } from "next";
import { ProductPage } from "@/features/product/ProductPage";

type Props = { params: Promise<{ id: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { id } = await params;
  return { title: decodeURIComponent(id).replace(/-/g, " ") };
}

/** `id` is the product's slug (or id); the page loads it from the API. */
export default async function Page({ params }: Props) {
  const { id } = await params;
  return <ProductPage idOrSlug={decodeURIComponent(id)} />;
}
