import type { Metadata } from "next";
import { Staff } from "@/features/SettingsPages";

export const metadata: Metadata = { title: "Staff" };

export default function Page() {
  return <Staff />;
}
