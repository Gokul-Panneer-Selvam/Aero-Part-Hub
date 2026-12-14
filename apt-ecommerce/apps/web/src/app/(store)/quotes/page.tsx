import type { Metadata } from "next";
import { QuotePage } from "@/features/quotes/QuotePage";

export const metadata: Metadata = { title: "Bulk & custom quote" };

export default function Page() {
  return <QuotePage />;
}
