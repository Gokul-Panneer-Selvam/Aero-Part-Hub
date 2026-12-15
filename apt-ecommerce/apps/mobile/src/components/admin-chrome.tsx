import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { Animated, Image, Linking, Pressable, ScrollView, StyleSheet, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { Feather } from "@expo/vector-icons";
import { usePathname, useRouter } from "expo-router";
import { colors, radii, spacing } from "@aeroparthub/design-tokens";
import { useAdminStore } from "@aeroparthub/store";
import { adminNavGroupsFor, adminSegment, type AdminPageId } from "@aeroparthub/utils";
import { logoImage } from "@/lib/images";
import { Text, TextInput } from "@/components/text";
import { Card } from "@/components/ui";

/** Where the customer storefront web app runs (the "View store" link). */
const STORE_URL = process.env.EXPO_PUBLIC_STORE_URL ?? "http://localhost:3000";

export const adminHref = (id: AdminPageId) => (id === "add-product" ? "/admin/product/new" : `/admin${adminSegment(id) ? `/${adminSegment(id)}` : ""}`);
type FeatherName = keyof typeof Feather.glyphMap;

/* ───────────── Header + slide-out sidebar (role-aware nav) ───────────── */

const DRAWER_WIDTH = 288;

/** The web admin's nav, as a left sidebar that slides in from the menu icon. */
function AdminSidebar({ visible, onClose }: { visible: boolean; onClose: () => void }) {
  const router = useRouter();
  const pathname = usePathname();
  const insets = useSafeAreaInsets();
  const session = useAdminStore((s) => s.session);
  const signOut = useAdminStore((s) => s.signOut);
  const role = session?.role ?? "Support";
  const initials = (session?.name ?? "").split(" ").map((p) => p[0]).slice(0, 2).join("").toUpperCase();
  const slide = useRef(new Animated.Value(-DRAWER_WIDTH)).current;
  const fade = useRef(new Animated.Value(0)).current;
  const [mounted, setMounted] = useState(visible);

  useEffect(() => {
    if (visible) {
      setMounted(true);
      Animated.parallel([Animated.timing(slide, { toValue: 0, duration: 220, useNativeDriver: true }), Animated.timing(fade, { toValue: 1, duration: 220, useNativeDriver: true })]).start();
    } else {
      Animated.parallel([Animated.timing(slide, { toValue: -DRAWER_WIDTH, duration: 180, useNativeDriver: true }), Animated.timing(fade, { toValue: 0, duration: 180, useNativeDriver: true })]).start(() => setMounted(false));
    }
  }, [visible, slide, fade]);

  const go = (href: string) => { onClose(); router.replace(href as never); };
  if (!mounted && !visible) return null;

  return (
    <View style={[StyleSheet.absoluteFill, { flexDirection: "row", zIndex: 50 }]} pointerEvents="box-none">
      <View style={{ flex: 1, flexDirection: "row" }} pointerEvents="box-none">
        <Animated.View style={[styles.drawer, { width: DRAWER_WIDTH, paddingTop: insets.top + 8, paddingBottom: insets.bottom + 12, transform: [{ translateX: slide }] }]} accessibilityViewIsModal>
          <View style={styles.drawerHead}>
            <Image source={logoImage} style={{ width: 76, height: 44 }} resizeMode="contain" />
            <Pressable onPress={onClose} hitSlop={10} accessibilityRole="button" accessibilityLabel="Close menu"><Feather name="x" size={22} color={colors.ink} /></Pressable>
          </View>
          <View style={styles.workspace}>
            <View style={styles.workspaceAvatar}><Text style={{ color: "#fff", fontWeight: "700" }}>Z</Text></View>
            <View style={{ flex: 1 }}><Text style={styles.small}>Workspace</Text><Text style={{ fontWeight: "700", color: colors.ink }}>{role === "Owner/Admin" ? "Owner Console" : `${role.replace(" Manager", "")} Desk`}</Text></View>
          </View>
          <ScrollView style={{ flex: 1 }} contentContainerStyle={{ gap: 2, paddingHorizontal: spacing.md }}>
            {adminNavGroupsFor(role).map((group) => (
              <View key={group.name}>
                <Text style={styles.navLabel}>{group.name.toUpperCase()}</Text>
                {group.items.map((item) => {
                  const href = adminHref(item.id);
                  const active = item.id !== "add-product" && (pathname === href || (item.id !== "dashboard" && pathname.startsWith(`${href}/`)));
                  return (
                    <Pressable key={item.id} onPress={() => go(href)} style={[styles.navItem, active && styles.navItemActive]} accessibilityRole="link" accessibilityState={{ selected: active }}>
                      <Feather name={item.icon as FeatherName} size={17} color={active ? colors.violet : colors.navText} />
                      <Text style={[styles.navText, active && { color: colors.violet }]}>{item.label}</Text>
                    </Pressable>
                  );
                })}
              </View>
            ))}
          </ScrollView>
          <View style={styles.drawerFoot}>
            <View style={styles.profile}><Text style={{ color: "#fff", fontSize: 12, fontWeight: "700" }}>{initials}</Text></View>
            <View style={{ flex: 1 }}><Text style={{ fontWeight: "700", color: colors.ink, fontSize: 13 }} numberOfLines={1}>{session?.name}</Text><Text style={styles.small}>{role}</Text></View>
            <Pressable onPress={() => { onClose(); signOut(); router.replace("/admin/login" as never); }} hitSlop={8} accessibilityRole="button" accessibilityLabel="Sign out"><Feather name="log-out" size={19} color={colors.ink} /></Pressable>
          </View>
        </Animated.View>
        <Animated.View style={[{ flex: 1, backgroundColor: "#0c072180" }, { opacity: fade }]}>
          <Pressable style={{ flex: 1 }} onPress={onClose} accessibilityRole="button" accessibilityLabel="Close menu overlay" />
        </Animated.View>
      </View>
    </View>
  );
}

const DrawerContext = createContext<{ open: () => void }>({ open: () => {} });

/** Wrap the admin screens once (admin/_layout.tsx): owns the sidebar so it overlays the whole screen. */
export function AdminDrawerProvider({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <DrawerContext.Provider value={{ open: () => setOpen(true) }}>
      <View style={{ flex: 1 }}>
        {children}
        <AdminSidebar visible={open} onClose={() => setOpen(false)} />
      </View>
    </DrawerContext.Provider>
  );
}

function AdminHeader() {
  const router = useRouter();
  const insets = useSafeAreaInsets();
  const drawer = useContext(DrawerContext);
  return (
    <View style={[styles.header, { paddingTop: insets.top + 10 }]}>
      <View style={styles.headerLeft}>
        <Pressable onPress={drawer.open} hitSlop={10} style={styles.menuBtn} accessibilityRole="button" accessibilityLabel="Open menu"><Feather name="menu" size={22} color={colors.ink} /></Pressable>
        <Pressable onPress={() => router.replace("/admin" as never)} accessibilityRole="link" accessibilityLabel="AeroPartHub admin home"><Image source={logoImage} style={{ width: 76, height: 44 }} resizeMode="contain" /></Pressable>
      </View>
      <Pressable onPress={() => void Linking.openURL(STORE_URL)} hitSlop={8} accessibilityRole="link" accessibilityLabel="View store"><Text style={styles.link}>View store</Text></Pressable>
    </View>
  );
}

export function AdminTop() {
  return <AdminHeader />;
}

/* ───────────── Page scaffolding ───────────── */

export function AdminHeading({ title, subtitle, action }: { title: string; subtitle?: string; action?: ReactNode }) {
  return (
    <View style={{ gap: 6 }}>
      <View style={styles.crumbs}><Text style={styles.crumb}>AeroPartHub</Text><Feather name="chevron-right" size={12} color={colors.muted} /><Text style={styles.crumb} numberOfLines={1}>{title}</Text></View>
      <Text style={styles.h1}>{title}</Text>
      {subtitle ? <Text style={{ fontSize: 13, color: colors.muted, lineHeight: 19 }}>{subtitle}</Text> : null}
      {action ? <View style={{ marginTop: 8, flexDirection: "row" }}>{action}</View> : null}
    </View>
  );
}

/** ScrollView with the admin header and nav on top; content padded like the web `.za-content`. */
export function AdminScroll({ children, bottom = 40 }: { children: ReactNode; bottom?: number }) {
  return (
    <ScrollView style={{ flex: 1, backgroundColor: colors.mist }} contentContainerStyle={{ paddingBottom: bottom }} keyboardShouldPersistTaps="handled">
      <AdminTop />
      <View style={{ padding: spacing.lg, gap: spacing.lg }}>{children}</View>
    </ScrollView>
  );
}

/** White card with a title (+ optional subtitle / right-hand content) and a divider, like `za-card` + `za-card-head`. */
export function AdminCard({ title, subtitle, right, children, flush }: { title?: string; subtitle?: string; right?: ReactNode; children?: ReactNode; flush?: boolean }) {
  return (
    <Card style={{ padding: 0, overflow: "hidden" }}>
      {title ? (
        <View style={styles.cardHead}>
          <View style={{ flex: 1, gap: 2 }}><Text style={styles.cardTitle}>{title}</Text>{subtitle ? <Text style={{ fontSize: 11, color: colors.muted }}>{subtitle}</Text> : null}</View>
          {right}
        </View>
      ) : null}
      <View style={flush ? undefined : { padding: spacing.lg, gap: spacing.md }}>{children}</View>
    </Card>
  );
}

export function KpiCard({ label, value, hint, icon }: { label: string; value: string; hint: string; icon: FeatherName }) {
  return (
    <Card style={{ gap: 10 }}>
      <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
        <Text style={{ fontSize: 12, color: colors.muted }}>{label}</Text>
        <View style={styles.kpiIcon}><Feather name={icon} size={15} color={colors.violet} /></View>
      </View>
      <Text style={styles.kpiValue}>{value}</Text>
      <Text style={{ fontSize: 11, color: colors.muted }}>{hint}</Text>
    </Card>
  );
}

export function BarRow({ label, value, percent }: { label: string; value: string; percent: number }) {
  return (
    <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
      <Text style={{ width: 88, fontSize: 12, color: colors.ink }} numberOfLines={1}>{label}</Text>
      <View style={styles.track}><View style={[styles.fill, { width: `${Math.max(2, Math.min(100, percent))}%` }]} /></View>
      <Text style={{ width: 36, textAlign: "right", fontSize: 12, fontWeight: "700", color: colors.ink }}>{value}</Text>
    </View>
  );
}

export function MiniStat({ label, value }: { label: string; value: string }) {
  return <View style={styles.miniStat}><Text style={{ fontSize: 11, color: colors.muted }}>{label}</Text><Text style={{ fontSize: 20, fontWeight: "700", color: colors.ink }}>{value}</Text></View>;
}

export function PillTabs({ tabs, active, onChange }: { tabs: { id: string; label: string; count?: number }[]; active: string; onChange: (id: string) => void }) {
  return (
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }}>
      {tabs.map((t) => (
        <Pressable key={t.id} onPress={() => onChange(t.id)} style={[styles.tab, active === t.id && styles.tabActive]} accessibilityRole="tab" accessibilityState={{ selected: active === t.id }}>
          <Text style={{ fontSize: 12, fontWeight: "700", color: active === t.id ? "#fff" : colors.ink }}>{t.label}</Text>
          {t.count !== undefined && <View style={[styles.tabCount, active === t.id && { backgroundColor: "#ffffff30" }]}><Text style={{ fontSize: 10, fontWeight: "700", color: active === t.id ? "#fff" : colors.violet }}>{t.count}</Text></View>}
        </Pressable>
      ))}
    </ScrollView>
  );
}

/** One list row inside a flush `AdminCard` (the phone equivalent of a table row). */
export function ListRow({ children, onPress, last }: { children: ReactNode; onPress?: () => void; last?: boolean }) {
  const body = <View style={[styles.row, !last && styles.rowBorder]}>{children}</View>;
  return onPress ? <Pressable onPress={onPress} accessibilityRole="button">{body}</Pressable> : body;
}

export function Field({ label, children }: { label: string; children: ReactNode }) {
  return <View style={{ gap: 4 }}><Text style={styles.small}>{label}</Text>{children}</View>;
}

const styles = StyleSheet.create({
  headerLeft: { flexDirection: "row", alignItems: "center", gap: 12 },
  menuBtn: { width: 40, height: 40, borderRadius: 12, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceTint, alignItems: "center", justifyContent: "center" },
  drawer: { backgroundColor: "#fff", height: "100%", shadowColor: "#12307f", shadowOpacity: 0.25, shadowRadius: 18, shadowOffset: { width: 4, height: 0 }, elevation: 16 },
  drawerHead: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", paddingHorizontal: spacing.lg, paddingBottom: 8 },
  drawerFoot: { flexDirection: "row", alignItems: "center", gap: 10, marginHorizontal: spacing.md, paddingTop: 12, borderTopWidth: 1, borderTopColor: colors.border },
  navLabel: { fontSize: 10, fontWeight: "700", letterSpacing: 1.4, color: colors.muted, paddingHorizontal: 12, paddingVertical: 8 },
  header: { backgroundColor: "#fff", paddingHorizontal: spacing.lg, paddingBottom: 8, flexDirection: "row", alignItems: "center", justifyContent: "space-between", borderBottomWidth: 1, borderBottomColor: colors.border },
  headerActions: { flexDirection: "row", alignItems: "center", gap: 14 },
  link: { fontSize: 12, color: colors.ink },
  nav: { backgroundColor: "#fff", paddingHorizontal: spacing.md, paddingTop: 8, paddingBottom: 14, gap: 2, borderBottomWidth: 1, borderBottomColor: colors.border },
  workspace: { flexDirection: "row", alignItems: "center", gap: 10, padding: 8, marginHorizontal: spacing.md, marginBottom: 6, borderRadius: radii.md, backgroundColor: colors.surfaceTint },
  workspaceAvatar: { width: 30, height: 30, borderRadius: 9, backgroundColor: colors.plum, alignItems: "center", justifyContent: "center" },
  profile: { width: 30, height: 30, borderRadius: 15, backgroundColor: colors.violet, alignItems: "center", justifyContent: "center" },
  small: { fontSize: 11, color: colors.muted },
  navItem: { flexDirection: "row", alignItems: "center", gap: 12, paddingVertical: 11, paddingHorizontal: 12, borderRadius: radii.md },
  navItemActive: { backgroundColor: colors.violetBg },
  navText: { fontSize: 13, fontWeight: "600", color: colors.navText },
  crumbs: { flexDirection: "row", alignItems: "center", gap: 4 },
  crumb: { fontSize: 12, color: colors.muted },
  h1: { fontSize: 30, fontWeight: "700", color: colors.ink, letterSpacing: -0.8, lineHeight: 34 },
  cardHead: { flexDirection: "row", alignItems: "center", gap: 10, padding: spacing.lg, borderBottomWidth: 1, borderBottomColor: colors.border },
  cardTitle: { fontSize: 16, fontWeight: "700", color: colors.ink },
  kpiIcon: { width: 34, height: 34, borderRadius: 10, backgroundColor: colors.violetBg, alignItems: "center", justifyContent: "center" },
  kpiValue: { fontSize: 28, fontWeight: "700", color: colors.ink, letterSpacing: -0.6 },
  track: { flex: 1, height: 8, borderRadius: 4, backgroundColor: colors.violetBg, overflow: "hidden" },
  fill: { height: 8, borderRadius: 4, backgroundColor: colors.violet },
  miniStat: { width: "48%", flexGrow: 1, gap: 2, backgroundColor: "#fff", borderRadius: radii.lg, borderWidth: 1, borderColor: colors.border, padding: spacing.md },
  tab: { flexDirection: "row", alignItems: "center", gap: 8, paddingVertical: 9, paddingHorizontal: 14, borderRadius: radii.pill, borderWidth: 1, borderColor: colors.border, backgroundColor: "#fff" },
  tabActive: { backgroundColor: colors.violet, borderColor: colors.violet },
  tabCount: { minWidth: 20, height: 20, borderRadius: 10, backgroundColor: colors.violetBg, alignItems: "center", justifyContent: "center", paddingHorizontal: 5 },
  input: { backgroundColor: "#fff", borderWidth: 1, borderColor: colors.border, borderRadius: radii.md, paddingHorizontal: 14, height: 46, fontSize: 14, color: colors.ink },
  multi: { height: 100, paddingTop: 12, textAlignVertical: "top" },
  mini: { flexDirection: "row", alignItems: "center", gap: 4, paddingVertical: 7, paddingHorizontal: 12, borderRadius: radii.md, borderWidth: 1, borderColor: colors.border, backgroundColor: "#fff" },
  row: { padding: spacing.lg, gap: 6 },
  rowBorder: { borderBottomWidth: 1, borderBottomColor: "#eef0f6" },
});

/* ───────────── Form controls shared by the admin screens ───────────── */

export function AdminInput(props: React.ComponentProps<typeof TextInput>) {
  return <TextInput {...props} style={[styles.input, props.multiline && styles.multi, props.style]} />;
}

/** Single-select (or multi-select) chip row. */
export function Chips<T extends string | number>({ options, value, onChange, multi }: { options: { value: T; label: string }[]; value: T | T[]; onChange: (v: T) => void; multi?: boolean }) {
  const selected = (v: T) => (multi ? (value as T[]).includes(v) : value === v);
  return (
    <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>
      {options.map((o) => (
        <Pressable key={String(o.value)} onPress={() => onChange(o.value)} style={[styles.tab, selected(o.value) && styles.tabActive]} accessibilityRole={multi ? "checkbox" : "radio"} accessibilityState={multi ? { checked: selected(o.value) } : { selected: selected(o.value) }}>
          <Text style={{ fontSize: 12, fontWeight: "600", color: selected(o.value) ? "#fff" : colors.ink }}>{o.label}</Text>
        </Pressable>
      ))}
    </View>
  );
}

export function Detail({ label, value }: { label: string; value: string }) {
  return <View style={{ gap: 1 }}><Text style={{ fontSize: 11, color: colors.muted }}>{label}</Text><Text style={{ fontSize: 13, fontWeight: "700", color: colors.ink }}>{value}</Text></View>;
}

export function MiniButton({ label, onPress, icon }: { label: string; onPress: () => void; icon?: FeatherName }) {
  return (
    <Pressable style={styles.mini} onPress={onPress} accessibilityRole="button" accessibilityLabel={label}>
      {icon ? <Feather name={icon} size={12} color={colors.ink} /> : null}<Text style={{ fontSize: 12, fontWeight: "600", color: colors.ink }}>{label}</Text>
    </Pressable>
  );
}

export function AdminSearch({ value, onChangeText, placeholder = "Search…" }: { value: string; onChangeText: (v: string) => void; placeholder?: string }) {
  return (
    <View style={{ flexDirection: "row", alignItems: "center", gap: 8, backgroundColor: "#fff", borderWidth: 1, borderColor: colors.border, borderRadius: radii.md, paddingHorizontal: 12, height: 42 }}>
      <Feather name="search" size={15} color={colors.muted} />
      <TextInput value={value} onChangeText={onChangeText} placeholder={placeholder} style={{ flex: 1, fontSize: 13, color: colors.ink, paddingVertical: 0 }} autoCapitalize="none" />
      {value ? (
        <Pressable onPress={() => onChangeText("")} hitSlop={8} accessibilityLabel="Clear search">
          <Feather name="x" size={14} color={colors.muted} />
        </Pressable>
      ) : null}
    </View>
  );
}
