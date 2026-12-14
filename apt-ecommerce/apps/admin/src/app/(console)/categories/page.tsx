import type { Metadata } from "next";
import { Categories } from "@/features/Catalogue";

export const metadata: Metadata = { title: "Categories" };

export default function Page() {
  return <Categories />;
}
