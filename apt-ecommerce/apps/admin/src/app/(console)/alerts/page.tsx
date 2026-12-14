import type { Metadata } from "next";
import { Alerts } from "@/features/InventoryTools";

export const metadata: Metadata = { title: "Alerts" };

export default function Page() {
  return <Alerts />;
}
