import type { Metadata } from "next";
import { Deals } from "@/features/Marketing";

export const metadata: Metadata = { title: "Deals" };

export default function Page() {
  return <Deals />;
}
