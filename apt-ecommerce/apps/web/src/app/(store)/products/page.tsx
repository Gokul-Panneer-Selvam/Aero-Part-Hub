import type { Metadata } from "next";
import { CatalogPage } from "@/features/catalog/CatalogPage";

export const metadata: Metadata = { title: "Browse gear" };

export default function Page() {
  return <CatalogPage />;
}
