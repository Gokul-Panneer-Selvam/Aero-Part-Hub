import type { Metadata } from "next";
import { SalesInsights } from "@/features/Reports";

export const metadata: Metadata = { title: "Sales insights" };

export default function Page() {
  return <SalesInsights />;
}
