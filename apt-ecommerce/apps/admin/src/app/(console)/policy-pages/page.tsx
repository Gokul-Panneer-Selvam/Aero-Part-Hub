import type { Metadata } from "next";
import { PolicyPages } from "@/features/SettingsPages";

export const metadata: Metadata = { title: "Policy pages" };

export default function Page() {
  return <PolicyPages />;
}
