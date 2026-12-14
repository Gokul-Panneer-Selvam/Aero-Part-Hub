import type { Metadata } from "next";
import { HomepageCategoriesPage } from "@/features/Storefront";

export const metadata: Metadata = { title: "Homepage categories" };

export default function Page() {
  return <HomepageCategoriesPage />;
}
