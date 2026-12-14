import type { Metadata } from "next";
import { Coupons } from "@/features/Marketing";

export const metadata: Metadata = { title: "Coupons" };

export default function Page() {
  return <Coupons />;
}
