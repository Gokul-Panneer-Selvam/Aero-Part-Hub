import type { Metadata } from "next";
import { WishlistPage } from "@/features/catalog/WishlistPage";

export const metadata: Metadata = { title: "Wishlist" };

export default function Page() {
  return <WishlistPage />;
}
