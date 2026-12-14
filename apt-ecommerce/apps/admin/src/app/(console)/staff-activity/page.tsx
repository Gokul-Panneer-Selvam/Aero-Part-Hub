import type { Metadata } from "next";
import { StaffActivity } from "@/features/SettingsPages";

export const metadata: Metadata = { title: "Staff activity" };

export default function Page() {
  return <StaffActivity />;
}
