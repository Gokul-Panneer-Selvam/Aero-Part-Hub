import type { Metadata } from "next";
import { IncomingStock } from "@/features/InventoryTools";

export const metadata: Metadata = { title: "Incoming stock" };

export default function Page() {
  return <IncomingStock />;
}
