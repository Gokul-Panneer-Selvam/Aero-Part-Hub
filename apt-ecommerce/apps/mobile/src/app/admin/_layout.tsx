import { useEffect, useState } from "react";
import { Redirect, Stack, usePathname } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { colors } from "@aeroparthub/design-tokens";
import { useAdminStore } from "@aeroparthub/store";
import { ADMIN_GROUPS, adminHomeFor, canOpen, type AdminPageId } from "@aeroparthub/utils";
import { AdminDrawerProvider, adminHref } from "@/components/admin-chrome";

const PAGES = ADMIN_GROUPS.flatMap((g) => g.items.map((i) => i.id));
const pageOf = (pathname: string): AdminPageId | null => {
  const seg = pathname.split("/")[2];
  if (!seg) return "dashboard";
  if (seg === "product") return "products";
  return PAGES.includes(seg as AdminPageId) ? (seg as AdminPageId) : null;
};

/**
 * Admin section guard. Staff session required for everything except /admin/login; role decides which pages open.
 * Screens draw their own header + nav (see components/admin-chrome.tsx), mirroring the web admin phone view.
 */
export default function AdminLayout() {
  const pathname = usePathname();
  const session = useAdminStore((s) => s.session);
  const [hydrated, setHydrated] = useState(() => useAdminStore.persist.hasHydrated());
  useEffect(() => useAdminStore.persist.onFinishHydration(() => setHydrated(true)), []);

  if (!hydrated) return null;
  const onLogin = pathname === "/admin/login";
  if (!session && !onLogin) return <Redirect href="/admin/login" />;
  if (session && onLogin) return <Redirect href={adminHref(adminHomeFor(session.role)) as never} />;
  const page = pageOf(pathname);
  if (session && page && !canOpen(session.role, page)) return <Redirect href={adminHref(adminHomeFor(session.role)) as never} />;

  return (
    <>
      <StatusBar style="dark" />
      <AdminDrawerProvider>
        <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.mist } }} />
      </AdminDrawerProvider>
    </>
  );
}
