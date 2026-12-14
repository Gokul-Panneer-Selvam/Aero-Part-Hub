import type { Metadata } from "next";
import { Support } from "@/features/Operations";

export const metadata: Metadata = { title: "Support" };

export default function Page() {
  return <Support />;
}
