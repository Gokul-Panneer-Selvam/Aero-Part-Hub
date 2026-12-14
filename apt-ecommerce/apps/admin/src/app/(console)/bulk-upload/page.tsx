import type { Metadata } from "next";
import { BulkUpload } from "@/features/InventoryTools";

export const metadata: Metadata = { title: "Bulk upload" };

export default function Page() {
  return <BulkUpload />;
}
