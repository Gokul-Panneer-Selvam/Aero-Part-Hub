import type { Metadata } from "next";
import { PoliciesPage } from "@/features/policies/InfoPages";

export const metadata: Metadata = { title: "Policies & compliance" };

export default function Page() {
  return <PoliciesPage />;
}
