import { useEffect, useState } from "react";
import { Image, Pressable, View } from "react-native";
import { Feather } from "@expo/vector-icons";
import { useHomeCategories, useSaveHomeCategories } from "@aeroparthub/data";
import { colors } from "@aeroparthub/design-tokens";
import { useUiStore } from "@aeroparthub/store";
import type { HomeCategory } from "@aeroparthub/types";
import { AdminCard, AdminHeading, AdminInput, AdminScroll, ListRow } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Button, Empty } from "@/components/ui";
import { categoryImage } from "@/lib/images";

const typeOf = (name: string) => (/motor/i.test(name) ? "motor" : /propeller|airframe|camera|drone/i.test(name) ? "drone" : /batter|cell/i.test(name) ? "battery" : /charger/i.test(name) ? "charger" : /remote|case/i.test(name) ? "toy" : "module") as Parameters<typeof categoryImage>[0];

export default function HomepageCategoriesPage() {
  const showToast = useUiStore((s) => s.showToast);
  const { data: stored, isLoading } = useHomeCategories();
  const save = useSaveHomeCategories();
  const [list, setList] = useState<HomeCategory[] | null>(null);
  useEffect(() => { if (stored && !list) setList(stored); }, [stored, list]);

  if (isLoading || !list) return <AdminScroll><Empty icon="loader" title="Loading categories…" /></AdminScroll>;
  const patch = (i: number, change: Partial<HomeCategory>) => setList(list.map((c, idx) => (idx === i ? { ...c, ...change } : c)));
  const move = (i: number, d: number) => { const t = i + d; if (t < 0 || t >= list.length) return; const next = [...list]; [next[i], next[t]] = [next[t], next[i]]; setList(next); };

  return (
    <AdminScroll>
      <AdminHeading title="Homepage categories" subtitle="Choose which categories appear as tiles on the storefront home page, and their order." action={<Button label="Apply to storefront" icon="check" onPress={() => save.mutate(list, { onSuccess: () => showToast("Homepage categories applied.") })} disabled={save.isPending} />} />
      <AdminCard title="Tiles" subtitle={`${list.filter((c) => c.visible).length} visible`} flush>
        {list.map((c, i) => (
          <ListRow key={c.id} last={i === list.length - 1}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
              <Pressable onPress={() => patch(i, { visible: !c.visible })} hitSlop={8} accessibilityRole="checkbox" accessibilityState={{ checked: c.visible }} accessibilityLabel={`Show ${c.name}`}><Feather name={c.visible ? "check-square" : "square"} size={20} color={c.visible ? colors.violet : colors.muted} /></Pressable>
              <Image source={categoryImage(typeOf(c.name))} style={{ width: 40, height: 34 }} resizeMode="contain" />
              <View style={{ flex: 1 }}><AdminInput style={{ height: 38, fontSize: 13 }} value={c.label} onChangeText={(v) => patch(i, { label: v })} /><Text style={{ fontSize: 10, color: colors.muted, marginTop: 2 }}>{c.name}</Text></View>
              <View style={{ gap: 6 }}>
                <Pressable onPress={() => move(i, -1)} disabled={i === 0} hitSlop={6} accessibilityLabel="Move up"><Feather name="arrow-up" size={16} color={i === 0 ? colors.border : colors.ink} /></Pressable>
                <Pressable onPress={() => move(i, 1)} disabled={i === list.length - 1} hitSlop={6} accessibilityLabel="Move down"><Feather name="arrow-down" size={16} color={i === list.length - 1 ? colors.border : colors.ink} /></Pressable>
              </View>
            </View>
          </ListRow>
        ))}
      </AdminCard>
    </AdminScroll>
  );
}
