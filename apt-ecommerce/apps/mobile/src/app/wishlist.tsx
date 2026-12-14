import { StyleSheet, View } from "react-native";
import { useRouter } from "expo-router";
import { useStoreCatalog } from "@aeroparthub/data";
import { useWishlistStore } from "@aeroparthub/store";
import { Crumbs, PageHeading, StoreScroll } from "@/components/chrome";
import { Button, Empty, ProductCard } from "@/components/ui";

export default function Wishlist() {
  const router = useRouter();
  const ids = useWishlistStore((s) => s.ids);
  const { products, isLoading } = useStoreCatalog();
  const saved = products.filter((p) => ids.includes(p.id));

  return (
    <StoreScroll>
      <Crumbs trail={[{ label: "Your wishlist" }]} />
      <PageHeading title="Your wishlist" subtitle="The gear you’ve saved for a future build." />
      {isLoading ? <Empty icon="loader" title="Loading your wishlist…" /> : saved.length ? (
        <View style={styles.grid}>{saved.map((p) => <View key={p.id} style={styles.cell}><ProductCard product={p} /></View>)}</View>
      ) : (
        <Empty icon="heart" title="No saved gear yet." hint="Keep a useful part close by with the heart button." action={<Button label="Browse the workshop" icon="arrow-right" onPress={() => router.push({ pathname: "/products", params: { source: "browse" } })} />} />
      )}
    </StoreScroll>
  );
}

const styles = StyleSheet.create({
  grid: { flexDirection: "row", flexWrap: "wrap", gap: 12 },
  cell: { width: "47.5%", flexGrow: 1 },
});
