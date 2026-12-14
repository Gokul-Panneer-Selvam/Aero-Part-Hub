import type { Metadata } from "next";
import { Returns } from "@/features/Operations";

export const metadata: Metadata = { title: "Returns" };

export default function Page() {
  return <Returns />;
}
