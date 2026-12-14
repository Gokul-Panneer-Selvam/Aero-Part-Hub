import type { Metadata } from "next";
import { QuotesList } from "@/features/Operations";

export const metadata: Metadata = { title: "Quotes" };

export default function Page() {
  return <QuotesList />;
}
