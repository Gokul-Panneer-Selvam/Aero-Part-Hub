import { useState, type ReactNode } from "react";
import { Image, Modal, Pressable, ScrollView, StyleSheet, View } from "react-native";
import { Text, TextInput } from "@/components/text";
import { Feather } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useQueryClient } from "@tanstack/react-query";
import { orderedBlueprints, useApi, useCustomerSession, useProfile, useStoreCatalog } from "@aeroparthub/data";
import { colors, radii, spacing } from "@aeroparthub/design-tokens";
import { selectCartCount, useCartStore, useUiStore, useWishlistStore } from "@aeroparthub/store";
import type { NavigationCategory } from "@aeroparthub/types";
import { getProductCategoryPath } from "@aeroparthub/utils";
import { STORE_TAGLINE } from "@aeroparthub/mock-data";
import { categoryImage, logoImage } from "@/lib/images";

type FeatherName = keyof typeof Feather.glyphMap;

/* ───────────── Utility bar ───────────── */

export function UtilityBar() {
  const insets = useSafeAreaInsets();
  return (
    <View style={[styles.utility, { paddingTop: insets.top, minHeight: 29 + insets.top }]}>
      <Feather name="truck" size={12} color="#c6d5fa" />
      <Text style={styles.utilityText}>Delivery in 3–5 business days across India</Text>
      <View style={styles.utilityDivider} />
      <Text style={styles.utilityText}>GST invoice available</Text>
    </View>
  );
}

/* ───────────── Header: logo, tagline, profile / wishlist / cart ───────────── */

function Badge({ count }: { count: number }) {
  if (count <= 0) return null;
  return <View style={styles.badge}><Text style={styles.badgeText}>{count}</Text></View>;
}

type MenuItem = { icon: FeatherName; label: string; href: string; danger?: boolean; divider?: boolean };

/** Profile menu in the top-right corner: account links plus About (all the footer information lives there). */
function ProfileMenu({ visible, onClose }: { visible: boolean; onClose: () => void }) {
  const router = useRouter();
  const api = useApi();
  const qc = useQueryClient();
  const showToast = useUiStore((s) => s.showToast);
  const { data: session } = useCustomerSession();
  const { data: profile } = useProfile(!!session);
  const signedIn = Boolean(session?.user);
  const displayName = profile?.fullName ?? (session?.user && "fullName" in session.user ? String(session.user.fullName) : "Guest");
  const displayEmail = profile?.email ?? session?.user?.email ?? "Sign in with email";
  const items: MenuItem[] = signedIn
    ? [
        { icon: "user", label: "My Profile", href: "/account" },
        { icon: "map-pin", label: "My Addresses", href: "/account" },
        { icon: "package", label: "My Orders", href: "/orders" },
        { icon: "heart", label: "Wishlist", href: "/wishlist" },
        { icon: "info", label: "About AeroPartHub", href: "/about", divider: true },
        { icon: "log-out", label: "Logout", href: "/", danger: true },
      ]
    : [
        { icon: "user", label: "Sign in or create account", href: "/login" },
        { icon: "heart", label: "Wishlist", href: "/wishlist" },
        { icon: "info", label: "About AeroPartHub", href: "/about", divider: true },
      ];
  const go = async (item: MenuItem) => {
    onClose();
    if (item.label === "Logout") {
      await api.auth.logout();
      qc.clear();
      router.replace("/");
      showToast("You have signed out.");
      return;
    }
    router.push(item.href as never);
  };
  return (
    <Modal visible={visible} transparent animationType="fade" onRequestClose={onClose}>
      <Pressable style={styles.backdrop} onPress={onClose} accessibilityLabel="Close menu">
        <View style={styles.menu} accessibilityRole="menu">
          <View style={styles.menuHead}>
            <Text style={{ fontWeight: "700", color: colors.ink }}>{displayName}</Text>
            <Text style={{ fontSize: 11, color: colors.muted }}>{displayEmail}</Text>
          </View>
          {items.map((item) => (
            <Pressable key={item.label} onPress={() => void go(item)} style={[styles.menuItem, item.divider && styles.menuDivider]} accessibilityRole="menuitem">
              <Feather name={item.icon} size={15} color={item.danger ? colors.dangerText : colors.violet} />
              <Text style={{ fontSize: 13, color: item.danger ? colors.dangerText : colors.ink, fontWeight: "500" }}>{item.label}</Text>
            </Pressable>
          ))}
        </View>
      </Pressable>
    </Modal>
  );
}

export function StoreHeader() {
  const router = useRouter();
  const cartCount = useCartStore(selectCartCount);
  const wishlistCount = useWishlistStore((s) => s.ids.length);
  const [menuOpen, setMenuOpen] = useState(false);
  return (
    <View style={styles.header}>
      <Pressable onPress={() => router.replace("/")} accessibilityRole="link" accessibilityLabel="AeroPartHub home">
        <Image source={logoImage} style={{ width: 84, height: 48 }} resizeMode="contain" />
        <Text style={styles.tagline}>{STORE_TAGLINE}</Text>
      </Pressable>
      <View style={styles.actions}>
        <Pressable onPress={() => setMenuOpen(true)} hitSlop={8} style={styles.iconBtn} accessibilityRole="button" accessibilityLabel="Profile menu">
          <Feather name="user" size={22} color={colors.ink} />
        </Pressable>
        <Pressable onPress={() => router.push("/wishlist")} hitSlop={8} style={styles.iconBtn} accessibilityRole="button" accessibilityLabel="Wishlist">
          <Feather name="heart" size={22} color={colors.ink} /><Badge count={wishlistCount} />
        </Pressable>
        <Pressable onPress={() => router.push("/cart")} hitSlop={8} style={styles.iconBtn} accessibilityRole="button" accessibilityLabel={`Cart with ${cartCount} items`}>
          <Feather name="shopping-cart" size={22} color={colors.ink} /><Badge count={cartCount} />
        </Pressable>
      </View>
      <ProfileMenu visible={menuOpen} onClose={() => setMenuOpen(false)} />
    </View>
  );
}

/* ───────────── Search ───────────── */

export function SearchBar() {
  const router = useRouter();
  const [q, setQ] = useState("");
  const submit = () => router.push({ pathname: "/products", params: { source: "search", q } });
  return (
    <View style={styles.searchWrap}>
    <View style={styles.search}>
      <Feather name="search" size={17} color={colors.muted} />
      <TextInput style={{ flex: 1, fontSize: 14, color: colors.ink, paddingVertical: 0 }} placeholder="What are we hunting for today?" value={q} onChangeText={setQ} onSubmitEditing={submit} returnKeyType="search" />
      <Pressable onPress={submit} hitSlop={8} accessibilityRole="button" accessibilityLabel="Search"><Feather name="arrow-right" size={16} color={colors.muted} /></Pressable>
    </View>
    </View>
  );
}

/* ───────────── Category nav + subcategory sheet ───────────── */

export const categoryParams = (name: string, sub = "") => ({
  pathname: "/products" as const,
  params: { source: sub ? "subcategory" : "category", category: name === "Brushless Motors" ? "Motors" : name, ...(sub ? { subcategory: sub } : {}) },
});

function SubcategorySheet({ item, onClose }: { item: NavigationCategory | null; onClose: () => void }) {
  const router = useRouter();
  return (
    <Modal visible={!!item} transparent animationType="slide" onRequestClose={onClose}>
      <Pressable style={styles.sheetBackdrop} onPress={onClose} accessibilityLabel="Close subcategories">
        <Pressable style={styles.sheet}>
          <View style={styles.menuHead}><Text style={{ fontSize: 16, fontWeight: "700", color: colors.ink }}>{item?.name}</Text><Text style={{ fontSize: 11, color: colors.muted }}>Subcategories</Text></View>
          <ScrollView style={{ maxHeight: 360 }}>
            {item?.subcategories.length ? item.subcategories.map((child) => (
              <Pressable key={child} style={styles.sheetRow} onPress={() => { onClose(); router.push(categoryParams(item.categoryName, child)); }} accessibilityRole="button">
                <Text style={{ fontSize: 14, color: colors.ink }}>{child}</Text><Feather name="arrow-right" size={14} color={colors.violet} />
              </Pressable>
            )) : <Text style={{ padding: 16, color: colors.muted, fontSize: 13 }}>No subcategories are listed for this category yet.</Text>}
          </ScrollView>
        </Pressable>
      </Pressable>
    </Modal>
  );
}

export function CategoryNav({ active }: { active?: "home" }) {
  const router = useRouter();
  const { products, navigationItems } = useStoreCatalog();
  const [open, setOpen] = useState<NavigationCategory | null>(null);
  return (
    <View style={styles.navWrap}>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.nav}>
        <Pressable onPress={() => router.replace("/")} style={[styles.navHome, active === "home" && { backgroundColor: colors.violetBg, borderColor: "#cad3e7" }]} accessibilityRole="button" accessibilityLabel="Go to shop home">
          <Feather name="home" size={18} color={colors.violet} />
        </Pressable>
        {navigationItems.map((item) => {
          const type = orderedBlueprints.find((b) => b.name === item.categoryName)?.visualType ?? products.find((p) => getProductCategoryPath(p)[0] === item.categoryName)?.type ?? "drone";
          return (
            <View key={item.name} style={styles.navItem}>
              <Pressable style={styles.navLink} onPress={() => router.push(categoryParams(item.categoryName))} accessibilityRole="button">
                <View style={styles.navThumb}><Image source={categoryImage(type)} style={{ width: 22, height: 22 }} resizeMode="contain" /></View>
                <Text style={styles.navText} numberOfLines={1}>{item.name}</Text>
              </Pressable>
              <Pressable onPress={() => setOpen(item)} hitSlop={8} accessibilityRole="button" accessibilityLabel={`Show ${item.name} subcategories`}><Feather name="chevron-down" size={13} color={colors.navText} /></Pressable>
            </View>
          );
        })}
        <Pressable onPress={() => router.push("/quotes")} style={styles.navStatic}><Text style={styles.navText}>Business</Text></Pressable>
        <Pressable onPress={() => router.push("/help")} style={styles.navStatic}><Text style={styles.navText}>Support</Text></Pressable>
      </ScrollView>
      <SubcategorySheet item={open} onClose={() => setOpen(null)} />
    </View>
  );
}

/** Everything above page content on every store screen, in the same order as the web app. */
export function StoreTop({ active }: { active?: "home" }) {
  return (
    <View>
      <UtilityBar />
      <StoreHeader />
      <SearchBar />
      <CategoryNav active={active} />
    </View>
  );
}

/** ScrollView with the shared chrome on top; page content is padded like the web `.za-content`. */
export function StoreScroll({ children, active, bottom = 40 }: { children: ReactNode; active?: "home"; bottom?: number }) {
  return (
    <ScrollView style={{ flex: 1, backgroundColor: colors.mist }} contentContainerStyle={{ paddingBottom: bottom }} keyboardShouldPersistTaps="handled">
      <StoreTop active={active} />
      <View style={{ padding: spacing.lg, gap: spacing.lg }}>{children}</View>
    </ScrollView>
  );
}

/* ───────────── Page heading + breadcrumbs ───────────── */

export function Crumbs({ trail }: { trail: { label: string; href?: string }[] }) {
  const router = useRouter();
  return (
    <View style={styles.crumbs}>
      <Pressable onPress={() => router.replace("/")} accessibilityRole="link"><Text style={styles.crumb}>Home</Text></Pressable>
      {trail.map((c, i) => (
        <View key={`${c.label}-${i}`} style={styles.crumbRow}>
          <Feather name="chevron-right" size={12} color={colors.muted} />
          {c.href ? <Pressable onPress={() => router.push(c.href as never)} accessibilityRole="link"><Text style={styles.crumb}>{c.label}</Text></Pressable> : <Text style={[styles.crumb, { color: "#959aa6" }]} numberOfLines={1}>{c.label}</Text>}
        </View>
      ))}
    </View>
  );
}

export function PageHeading({ title, subtitle, eyebrow }: { title: string; subtitle?: string; eyebrow?: string }) {
  return (
    <View style={{ gap: 4 }}>
      {eyebrow ? <Text style={styles.eyebrow}>{eyebrow}</Text> : null}
      <Text style={styles.h1}>{title}</Text>
      {subtitle ? <Text style={{ fontSize: 13, color: colors.muted, lineHeight: 19 }}>{subtitle}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  utility: { backgroundColor: colors.plum, minHeight: 29, paddingHorizontal: spacing.lg, flexDirection: "row", alignItems: "center", gap: 6 },
  utilityText: { color: "#f0f4fe", fontSize: 9, flexShrink: 1 },
  utilityDivider: { width: 1, height: 12, backgroundColor: "#ffffff45" },
  header: { backgroundColor: "#fff", paddingHorizontal: spacing.lg, paddingTop: 12, flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start" },
  tagline: { fontSize: 11, fontWeight: "700", color: "#14213d", marginTop: 2 },
  actions: { flexDirection: "row", alignItems: "center", gap: 18, paddingTop: 8 },
  iconBtn: { padding: 4 },
  badge: { position: "absolute", top: -4, right: -6, minWidth: 18, height: 18, borderRadius: 9, backgroundColor: colors.violet, alignItems: "center", justifyContent: "center", paddingHorizontal: 4 },
  badgeText: { color: "#fff", fontSize: 10, fontWeight: "700" },
  searchWrap: { backgroundColor: "#fff", paddingBottom: 14, paddingHorizontal: spacing.lg },
  search: { flexDirection: "row", alignItems: "center", gap: 10, height: 48, paddingHorizontal: 14, borderRadius: 12, borderWidth: 1, borderColor: "#dfe4ef", backgroundColor: colors.surfaceTint },
  navWrap: { backgroundColor: "#fff", borderTopWidth: 1, borderBottomWidth: 1, borderColor: colors.border },
  nav: { alignItems: "center", gap: 16, paddingHorizontal: spacing.lg, paddingVertical: 10 },
  navHome: { width: 34, height: 34, borderRadius: 9, borderWidth: 1, borderColor: "#dfe3ec", backgroundColor: colors.surfaceTint, alignItems: "center", justifyContent: "center" },
  navItem: { flexDirection: "row", alignItems: "center", gap: 4 },
  navLink: { flexDirection: "row", alignItems: "center", gap: 8 },
  navThumb: { width: 30, height: 30, borderRadius: 8, backgroundColor: colors.surfaceTint, alignItems: "center", justifyContent: "center" },
  navText: { fontSize: 13, fontWeight: "700", color: colors.navText },
  navStatic: { paddingVertical: 6 },
  backdrop: { flex: 1, backgroundColor: "#0c072133", alignItems: "flex-end", paddingTop: 92, paddingHorizontal: 12 },
  menu: { width: 250, backgroundColor: "#fff", borderRadius: radii.lg, borderWidth: 1, borderColor: colors.border, paddingVertical: 6, shadowColor: "#12307f", shadowOpacity: 0.18, shadowRadius: 16, shadowOffset: { width: 0, height: 8 }, elevation: 10 },
  menuHead: { paddingHorizontal: 14, paddingVertical: 10, borderBottomWidth: 1, borderBottomColor: colors.border },
  menuItem: { flexDirection: "row", alignItems: "center", gap: 10, paddingHorizontal: 14, paddingVertical: 11 },
  menuDivider: { borderTopWidth: 1, borderTopColor: colors.border },
  sheetBackdrop: { flex: 1, backgroundColor: "#0c072166", justifyContent: "flex-end" },
  sheet: { backgroundColor: "#fff", borderTopLeftRadius: 20, borderTopRightRadius: 20, paddingBottom: 24 },
  sheetRow: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", paddingHorizontal: 18, paddingVertical: 14, borderBottomWidth: 1, borderBottomColor: "#eef0f6" },
  crumbs: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: 4 },
  crumbRow: { flexDirection: "row", alignItems: "center", gap: 4, maxWidth: 240 },
  crumb: { fontSize: 12, color: colors.muted },
  eyebrow: { fontSize: 10, fontWeight: "700", letterSpacing: 1.4, color: colors.violet, textTransform: "uppercase" },
  h1: { fontSize: 30, fontWeight: "700", color: colors.ink, letterSpacing: -0.8, lineHeight: 34 },
});
