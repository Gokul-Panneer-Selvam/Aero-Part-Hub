import type { ReactNode } from "react";
import { StoreShell } from "@/components/layout/StoreShell";

// The shell reads the URL (?q= sync in the header). Until product data is prefetched on the server,
// keep the storefront dynamic instead of statically prerendering it.
export const dynamic = "force-dynamic";

export default function StoreLayout({ children }: { children: ReactNode }) {
  return <StoreShell>{children}</StoreShell>;
}
