import type { Metadata } from "next";
import { Inventory } from "@/features/Inventory";

export const metadata: Metadata = { title: "Inventory" };

export default function Page() {
  return <Inventory />;
}
