import type { Metadata } from "next";
import { HeroContentPage } from "@/features/Storefront";

export const metadata: Metadata = { title: "Hero content" };

export default function Page() {
  return <HeroContentPage />;
}
