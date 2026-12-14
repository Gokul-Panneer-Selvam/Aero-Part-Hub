import { Suspense } from "react";
import type { Metadata } from "next";
import { Products } from "@/features/Products";

export const metadata: Metadata = { title: "Products" };

export default function Page() {
  return <Suspense fallback={null}><Products /></Suspense>;
}
