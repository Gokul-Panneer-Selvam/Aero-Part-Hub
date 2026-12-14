import type { Metadata } from "next";
import { AbandonedCarts } from "@/features/Marketing";

export const metadata: Metadata = { title: "Abandoned carts" };

export default function Page() {
  return <AbandonedCarts />;
}
