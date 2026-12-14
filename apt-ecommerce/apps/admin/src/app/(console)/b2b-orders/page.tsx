import type { Metadata } from "next";
import { B2bOrders } from "@/features/Operations";

export const metadata: Metadata = { title: "B2B orders" };

export default function Page() {
  return <B2bOrders />;
}
