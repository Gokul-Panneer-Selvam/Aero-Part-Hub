import type { Metadata } from "next";
import { Dashboard } from "@/features/Dashboard";

export const metadata: Metadata = { title: "Overview" };

export default function Page() {
  return <Dashboard />;
}
