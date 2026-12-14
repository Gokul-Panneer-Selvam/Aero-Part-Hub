import type { Metadata } from "next";
import { Demand } from "@/features/InventoryTools";

export const metadata: Metadata = { title: "Demand" };

export default function Page() {
  return <Demand />;
}
