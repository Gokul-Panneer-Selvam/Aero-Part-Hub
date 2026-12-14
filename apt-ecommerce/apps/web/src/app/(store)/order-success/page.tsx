import type { Metadata } from "next";
import { SuccessPage } from "@/features/checkout/SuccessPage";

export const metadata: Metadata = { title: "Order confirmed" };

export default function Page() {
  return <SuccessPage />;
}
