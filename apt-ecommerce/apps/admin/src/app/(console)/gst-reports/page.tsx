import type { Metadata } from "next";
import { GstReports } from "@/features/Reports";

export const metadata: Metadata = { title: "GST reports" };

export default function Page() {
  return <GstReports />;
}
