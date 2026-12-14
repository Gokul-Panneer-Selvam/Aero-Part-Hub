import type { Metadata } from "next";
import { OfferBroadcast } from "@/features/Marketing";

export const metadata: Metadata = { title: "Offer broadcast" };

export default function Page() {
  return <OfferBroadcast />;
}
