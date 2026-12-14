import type { Metadata } from "next";
import { SupportPage } from "@/features/policies/InfoPages";

export const metadata: Metadata = { title: "Help & support" };

export default function Page() {
  return <SupportPage />;
}
