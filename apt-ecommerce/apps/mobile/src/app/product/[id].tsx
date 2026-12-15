import { useState } from "react";
import { Image, Modal, Pressable, ScrollView, StyleSheet, View } from "react-native";
import { Text, TextInput } from "@/components/text";
import { Feather } from "@expo/vector-icons";
import { useLocalSearchParams, useRouter } from "expo-router";
import {
  useCustomerSession, usePostReview, useProduct, useProductDetail, useProductReviews, useStoreCatalog,
} from "@aeroparthub/data";
import { colors, radii, spacing } from "@aeroparthub/design-tokens";
import { useCartStore, useUiStore, useWishlistStore } from "@aeroparthub/store";
import type { ReviewsPage } from "@aeroparthub/types";
import {
  buildProductReviews, errorMessage, formatMoney, formatMoneyWithPaise, getDiscountPercent, getProductPriceBreakdown, getProductSubcategory, getTopLevelCategory,
} from "@aeroparthub/utils";
import { categoryParams, Crumbs, StoreScroll } from "@/components/chrome";
import { Button, Card, Empty, Pill, ProductCard, SectionHeader } from "@/components/ui";
import { mediaSource, productImage } from "@/lib/images";

type Tab = "details" | "specifications" | "reviews" | "shipping";
const TABS: { id: Tab; label: string }[] = [
  { id: "details", label: "Product Details" },
  { id: "specifications", label: "Specifications" },
  { id: "reviews", label: "Ratings & Reviews" },
  { id: "shipping", label: "Shipping & Returns" },
];

export default function ProductScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const showToast = useUiStore((s) => s.showToast);
  const addToCart = useCartStore((s) => s.add);
  const toggleWishlist = useWishlistStore((s) => s.toggle);
  const saved = useWishlistStore((s) => s.ids.includes(Number(id)));

  const { data: product, isLoading } = useProduct(Number(id));
  const { data: detail } = useProductDetail(id);
  const { data: reviewsEnv } = useProductReviews(id);
  const { data: session } = useCustomerSession();
  const postReview = usePostReview(String(id));
  const { products } = useStoreCatalog();

  const [quantity, setQuantity] = useState(1);
  const [tab, setTab] = useState<Tab>("details");
  const [thumb, setThumb] = useState(0);
  const [fullscreen, setFullscreen] = useState(false);

  const [activeReviewId, setActiveReviewId] = useState<string | null>(null);
  const [mediaViewerUrl, setMediaViewerUrl] = useState<string | null>(null);
  const [writing, setWriting] = useState(false);
  const [reviewRating, setReviewRating] = useState(5);
  const [reviewTitle, setReviewTitle] = useState("");
  const [reviewBody, setReviewBody] = useState("");
  const [reviewError, setReviewError] = useState("");

  if (isLoading) return <StoreScroll><Empty icon="loader" title="Loading product…" /></StoreScroll>;
  if (!product) {
    return (
      <StoreScroll>
        <Empty
          icon="alert-circle"
          title="We couldn’t find that product."
          hint="It may have been removed from the catalogue."
          action={<Button label="Browse all gear" onPress={() => router.push({ pathname: "/products", params: { source: "browse" } })} />}
        />
      </StoreScroll>
    );
  }

  const price = getProductPriceBreakdown(product);
  const discount = product.original ? getDiscountPercent(price.customerPrice, product.original) : 0;
  const top = getTopLevelCategory(product);
  const sub = getProductSubcategory(product);
  const others = products.filter((p) => p.id !== product.id);
  const related = [...others.filter((p) => p.category === product.category || p.type === product.type), ...others.filter((p) => p.category !== product.category && p.type !== product.type)].slice(0, 4);
  const stockState = product.stock === 0 ? "Pre-order" : product.stock <= product.threshold ? "Low stock" : "In stock";

  const fallbackImg = productImage(product);
  const galleryImages = (detail?.images?.length ? detail.images : detail?.primaryImage ? [detail.primaryImage] : [])
    .map((img, i) => ({ key: img.id || String(i), source: mediaSource(img.url, fallbackImg) ?? fallbackImg, alt: img.alt || product.name }));
  const slides = galleryImages.length ? galleryImages : [{ key: "default", source: fallbackImg, alt: product.name }];
  const safeIndex = Math.min(thumb, slides.length - 1);

  const apiReviews = (reviewsEnv?.data ?? []) as ReviewsPage["data"];
  const reviewSummary = reviewsEnv?.meta["summary"] as ReviewsPage["summary"] | undefined;
  const fallbackReviews = buildProductReviews(product).map((r) => ({
    id: r.id,
    title: r.title,
    body: r.body,
    rating: r.rating,
    verifiedPurchase: r.verified,
    createdAt: r.date,
    author: { displayName: r.author, initials: r.author.slice(0, 2).toUpperCase() },
    media: [] as { id: string; kind: string; url: string }[],
  }));
  const reviewList = apiReviews.length ? apiReviews : fallbackReviews;
  const avgRating = reviewSummary?.average ?? product.rating;
  const totalReviews = reviewSummary?.count ?? product.reviews;
  const activeReview = reviewList.find((r) => r.id === activeReviewId) ?? null;

  const rows: [string, string][] = [...product.specs, ["Model / SKU", product.sku], ["Brand", product.brand], ["Category", product.category], ["Availability", product.stock > 0 ? `${product.stock} in stock` : "Pre-order"]];

  const submitReview = async () => {
    if (!reviewBody.trim()) return setReviewError("Write a short review before submitting.");
    setReviewError("");
    try {
      await postReview.mutateAsync({ rating: reviewRating, title: reviewTitle.trim(), body: reviewBody.trim(), mediaIds: [] });
      setWriting(false);
      setReviewTitle("");
      setReviewBody("");
      showToast("Thanks — your review is live.");
    } catch (e) {
      setReviewError(errorMessage(e));
    }
  };

  return (
    <StoreScroll>
      <Crumbs trail={[{ label: top, href: undefined }, { label: product.name }]} />

      <Pressable onPress={() => setFullscreen(true)} style={styles.gallery} accessibilityRole="button" accessibilityLabel="Open fullscreen gallery">
        <Image source={slides[safeIndex].source} style={{ width: "86%", height: "86%" }} resizeMode="contain" />
        <Pressable style={styles.heart} onPress={() => showToast(toggleWishlist(product.id) ? "Saved to your wishlist." : "Removed from your wishlist.")} accessibilityRole="button" accessibilityLabel={saved ? "Remove from wishlist" : "Add to wishlist"}>
          <Feather name="heart" size={18} color={saved ? colors.violet : colors.ink} />
        </Pressable>
        <View style={styles.expandBadge}>
          <Feather name="maximize-2" size={14} color={colors.ink} />
        </View>
      </Pressable>

      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 10 }}>
        {slides.map((s, i) => (
          <Pressable key={s.key} onPress={() => setThumb(i)} style={[styles.thumb, safeIndex === i && { borderColor: colors.violet, borderWidth: 2 }]} accessibilityRole="button" accessibilityLabel={`Show product image ${i + 1}`}>
            <Image source={s.source} style={{ width: "78%", height: "78%" }} resizeMode="contain" />
          </Pressable>
        ))}
      </ScrollView>

      <View style={{ gap: 8 }}>
        <View style={{ flexDirection: "row", gap: 8, flexWrap: "wrap" }}>
          <Pill>{stockState}</Pill>
          {product.bestSeller && <View style={styles.badge}><Text style={styles.badgeText}>Best Seller</Text></View>}
          {product.preOrder && <View style={styles.badge}><Text style={styles.badgeText}>Pre-order</Text></View>}
          {discount > 0 && <View style={[styles.badge, { backgroundColor: colors.violetBg }]}><Text style={[styles.badgeText, { color: colors.violet }]}>{discount}% off</Text></View>}
        </View>
        <Text style={styles.eyebrow}>{product.category} · {product.brand}</Text>
        <Text style={styles.title}>{product.name}</Text>
        <Text style={{ fontSize: 13, color: colors.muted }}><Text style={{ color: "#d9a420" }}>★ </Text><Text style={{ fontWeight: "700", color: "#9b6b00" }}>{avgRating.toFixed(1)}</Text> ({totalReviews} verified reviews)  <Text style={{ color: colors.violet, fontWeight: "700" }} onPress={() => { setTab("reviews"); setWriting(true); }}>Write a review</Text></Text>
        <Text style={{ fontSize: 14, color: colors.muted, lineHeight: 21 }}>{product.description || "Product description is being updated. Please review the specifications below."}</Text>
        <View style={{ flexDirection: "row", alignItems: "baseline", gap: 10, flexWrap: "wrap", marginTop: 4 }}>
          <Text style={{ fontSize: 34, fontWeight: "700", color: colors.ink, letterSpacing: -1 }}>{formatMoney(price.customerPrice)}</Text>
          {product.original ? <Text style={{ color: colors.muted, textDecorationLine: "line-through" }}>{formatMoney(product.original)}</Text> : null}
          {product.original ? <Text style={{ color: colors.success, fontWeight: "700", fontSize: 12 }}>Save {formatMoney(product.original - price.customerPrice)} ({discount}%)</Text> : null}
        </View>
        <Text style={{ fontSize: 11, color: colors.muted }}>Customer price includes GST · GST invoice available</Text>
      </View>

      <Card style={{ gap: 6, backgroundColor: colors.surfaceTint }}>
        {([["Base price", formatMoneyWithPaise(price.basePrice)], [`GST total · ${price.gstRate}%${price.hasConfiguredRate ? "" : " · demo rate"}`, formatMoneyWithPaise(price.totalGst)]] as const).map(([l, v]) => <TaxRow key={l} label={l} value={v} />)}
        <Text style={styles.taxHead}>Intra-state supply</Text>
        <TaxRow label={`CGST · ${price.gstRate / 2}%`} value={formatMoneyWithPaise(price.cgst)} /><TaxRow label={`SGST · ${price.gstRate / 2}%`} value={formatMoneyWithPaise(price.sgst)} />
        <Text style={styles.taxHead}>Inter-state alternative</Text>
        <TaxRow label={`IGST · ${price.gstRate}%`} value={formatMoneyWithPaise(price.igst)} />
        <Text style={{ fontSize: 10, color: colors.muted, lineHeight: 15, marginTop: 4 }}>CGST and SGST apply to intra-state supply; IGST is the alternative for inter-state orders. Confirm the GST rate from the verified product classification.</Text>
      </Card>

      <View style={{ flexDirection: "row", gap: 8, flexWrap: "wrap" }}>
        {([["shield", "Manufacturer warranty"], ["award", "Compliance guidance"], ["life-buoy", "Expert support"]] as const).map(([icon, label]) => <View key={label} style={styles.highlight}><Feather name={icon} size={14} color={colors.violet} /><Text style={{ fontSize: 11, color: colors.ink }}>{label}</Text></View>)}
      </View>
      <Text style={{ fontSize: 13, color: colors.success, fontWeight: "600" }}>{product.stock > 0 ? `${product.stock} in stock · dispatches in 24 hours` : "Pre-order available · estimated availability 18 Nov 2026"}</Text>

      <View style={{ flexDirection: "row", gap: 10, alignItems: "center" }}>
        <View style={styles.qty}>
          <Pressable disabled={quantity <= 1} onPress={() => setQuantity((v) => Math.max(1, v - 1))} style={styles.qtyBtn} accessibilityLabel="Decrease quantity"><Text style={styles.qtyText}>−</Text></Pressable>
          <Text style={{ fontWeight: "700", minWidth: 24, textAlign: "center", color: colors.ink }}>{quantity}</Text>
          <Pressable disabled={product.stock > 0 && quantity >= product.stock} onPress={() => setQuantity((v) => (product.stock > 0 ? Math.min(product.stock, v + 1) : v + 1))} style={styles.qtyBtn} accessibilityLabel="Increase quantity"><Text style={styles.qtyText}>+</Text></Pressable>
        </View>
        <Button label="Add to Cart" icon="shopping-cart" onPress={() => { addToCart(product.id, quantity); showToast("Boom! Added to your cart."); }} style={{ flex: 1 }} />
      </View>
      <Button label="Buy Now" variant="ghost" onPress={() => { addToCart(product.id, quantity); router.push("/checkout"); }} />
      <View style={{ flexDirection: "row", gap: 10 }}>
        <Button label={saved ? "Saved to Wishlist" : "Add to Wishlist"} icon="heart" variant="ghost" onPress={() => showToast(toggleWishlist(product.id) ? "Saved to your wishlist." : "Removed from your wishlist.")} style={{ flex: 1, paddingHorizontal: 8 }} />
        <Button label="Bulk Order Quote" icon="file-text" variant="ghost" onPress={() => router.push("/quotes")} style={{ flex: 1, paddingHorizontal: 8 }} />
      </View>

      <Card style={{ gap: 6 }}>
        <View style={{ flexDirection: "row", gap: 8, alignItems: "center" }}><Feather name="truck" size={16} color={colors.violet} /><Text style={{ fontWeight: "700", color: colors.ink }}>Delivery in 3–5 business days</Text></View>
        <Text style={{ fontSize: 12, color: colors.muted }}>Standard tracked courier delivery across India after manual dispatch.</Text>
      </Card>

      <View style={styles.strip}>
        {([["truck", "Delivery in 3–5 business days", "Tracked dispatch updates by email"], ["shield", "Secure Payments", "Safe checkout every time"], ["rotate-ccw", "Easy Returns", "Helpful replacement support"], ["life-buoy", "Expert Support", "Build advice when you need it"]] as const).map(([icon, t, s]) => (
          <View key={t} style={styles.stripItem}><Feather name={icon} size={20} color={colors.violet} /><View style={{ flex: 1 }}><Text style={{ fontWeight: "700", fontSize: 13, color: colors.ink }}>{t}</Text><Text style={{ fontSize: 11, color: colors.muted }}>{s}</Text></View></View>
        ))}
      </View>

      <View style={{ gap: 12 }}>
        <View><Text style={styles.eyebrow}>Everything you need to know</Text><Text style={styles.h2}>Product information</Text></View>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }}>
          {TABS.map((t) => <Pressable key={t.id} onPress={() => setTab(t.id)} style={[styles.tab, tab === t.id && styles.tabActive]} accessibilityRole="tab" accessibilityState={{ selected: tab === t.id }}><Text style={{ fontSize: 12, fontWeight: "700", color: tab === t.id ? "#fff" : colors.ink }}>{t.label}</Text></Pressable>)}
        </ScrollView>
        {tab === "details" && (
          <Card style={{ gap: 8 }}>
            <Text style={styles.eyebrow}>Made for your workbench</Text><Text style={styles.h3}>Product overview</Text>
            <Text style={styles.body}>{product.description || `${product.name} is built for reliable performance. Review the specifications before pairing it with other components.`}</Text>
            <Text style={styles.h4}>Key features</Text>
            {product.specs.slice(0, 4).map(([l, v]) => <Text key={l} style={styles.body}><Text style={{ color: colors.muted }}>{l}: </Text><Text style={{ fontWeight: "700" }}>{v}</Text></Text>)}
            <Text style={styles.h4}>What’s included</Text><Text style={styles.body}>Core product, setup guidance and manufacturer documentation. Exact in-box accessories may vary by product batch.</Text>
            {product.type === "drone" && <Text style={[styles.body, { color: colors.plum }]}>Check current DGCA guidance, airspace restrictions and local permissions before flying.</Text>}
          </Card>
        )}
        {tab === "specifications" && <Card style={{ padding: 0, overflow: "hidden" }}>{rows.map(([l, v], i) => <View key={l} style={[styles.specRow, i > 0 && { borderTopWidth: 1, borderTopColor: colors.border }]}><Text style={{ fontSize: 12, color: colors.muted }}>{l}</Text><Text style={{ fontSize: 13, fontWeight: "700", color: colors.ink, flexShrink: 1, textAlign: "right" }}>{v}</Text></View>)}</Card>}
        {tab === "reviews" && (
          <View style={{ gap: 10 }}>
            <Card style={{ gap: 12 }}>
              <View style={{ flexDirection: "row", gap: 14, alignItems: "center" }}>
                <Text style={{ fontSize: 40, fontWeight: "700", color: colors.ink }}>{avgRating.toFixed(1)}</Text>
                <View>
                  <Text style={{ color: "#d9a420", fontSize: 16 }}>{"★".repeat(Math.round(avgRating))}{"☆".repeat(5 - Math.round(avgRating))}</Text>
                  <Text style={{ fontSize: 12, color: colors.muted }}>{totalReviews} customer {totalReviews === 1 ? "review" : "reviews"}</Text>
                </View>
              </View>
              <View style={{ gap: 6 }}>
                {[5, 4, 3, 2, 1].map((stars) => {
                  const count = reviewSummary?.distribution?.[String(stars)] ?? reviewList.filter((r) => Math.round(r.rating) === stars).length;
                  const pct = totalReviews ? Math.round((count / totalReviews) * 100) : 0;
                  return (
                    <View key={stars} style={styles.distRow}>
                      <Text style={{ fontSize: 11, color: colors.muted, width: 46 }}>{stars} stars</Text>
                      <View style={styles.distTrack}><View style={[styles.distFill, { width: `${pct}%` }]} /></View>
                      <Text style={{ fontSize: 11, color: colors.muted, width: 32, textAlign: "right" }}>{pct}%</Text>
                    </View>
                  );
                })}
              </View>
              <Button label="Write a review" icon="edit-3" variant="ghost" onPress={() => setWriting(true)} />
            </Card>

            {reviewList.map((r) => (
              <Card key={r.id} style={{ gap: 6 }}>
                <Pressable onPress={() => setActiveReviewId(r.id)} style={{ gap: 4 }}>
                  <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
                    <Text style={{ fontWeight: "700", color: colors.ink }}>{r.author.displayName}</Text>
                    <Text style={{ fontSize: 12, fontWeight: "700", color: "#9b6b00" }}>★ {r.rating.toFixed(1)}</Text>
                  </View>
                  <Text style={{ fontSize: 11, color: colors.muted }}>{r.verifiedPurchase ? "Verified purchase" : "Customer review"} · {r.createdAt}</Text>
                  {r.title ? <Text style={{ fontWeight: "700", color: colors.ink }}>{r.title}</Text> : null}
                  <Text style={styles.body} numberOfLines={3}>{r.body}</Text>
                  <Text style={{ fontSize: 12, color: colors.violet, fontWeight: "700" }}>Read full review →</Text>
                </Pressable>
                {!!r.media?.length && (
                  <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8, marginTop: 4 }}>
                    {r.media.map((m) => (
                      <Pressable key={m.id} onPress={() => setMediaViewerUrl(m.url)} style={styles.reviewThumb}>
                        <Image source={mediaSource(m.url, fallbackImg) ?? fallbackImg} style={{ width: "100%", height: "100%" }} resizeMode="cover" />
                      </Pressable>
                    ))}
                  </ScrollView>
                )}
              </Card>
            ))}
          </View>
        )}
        {tab === "shipping" && (
          <View style={{ gap: 10 }}>
            {([["truck", "Delivery", "Delivery in 3–5 business days across India. Shipping charges are confirmed at checkout."], ["rotate-ccw", "Replacement support", "If an item arrives damaged or has a covered issue, contact support for guidance on the replacement process."], ["shield", "Warranty & care", "Manufacturer coverage and care guidance vary by product. Check the package documentation or contact our support team."]] as const).map(([icon, t, b]) => (
              <Card key={t} style={{ gap: 6 }}><Feather name={icon} size={20} color={colors.violet} /><Text style={styles.h3}>{t}</Text><Text style={styles.body}>{b}</Text></Card>
            ))}
          </View>
        )}
      </View>

      <View>
        <SectionHeader eyebrow="Parts that pair well" title="Related Products" subtitle="Compatible categories and useful additions." onViewAll={() => router.push(categoryParams(top, sub))} />
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.md }}>
          {related.map((p) => <ProductCard key={p.id} product={p} width={230} />)}
        </ScrollView>
      </View>

      {/* Fullscreen product image lightbox */}
      <Modal visible={fullscreen} transparent animationType="fade" onRequestClose={() => setFullscreen(false)}>
        <View style={styles.lightbox}>
          <Pressable style={styles.lightboxClose} onPress={() => setFullscreen(false)} accessibilityLabel="Close gallery"><Feather name="x" size={22} color="#fff" /></Pressable>
          <Image source={slides[safeIndex].source} style={{ width: "92%", height: "70%" }} resizeMode="contain" />
          <View style={{ flexDirection: "row", alignItems: "center", gap: 16 }}>
            <Pressable onPress={() => setThumb((safeIndex - 1 + slides.length) % slides.length)} style={styles.lightboxNav}><Feather name="chevron-left" size={20} color="#fff" /></Pressable>
            <Text style={{ color: "#fff", fontSize: 13 }}>{safeIndex + 1} / {slides.length}</Text>
            <Pressable onPress={() => setThumb((safeIndex + 1) % slides.length)} style={styles.lightboxNav}><Feather name="chevron-right" size={20} color="#fff" /></Pressable>
          </View>
        </View>
      </Modal>

      {/* Full review modal */}
      <Modal visible={!!activeReview} transparent animationType="slide" onRequestClose={() => setActiveReviewId(null)}>
        <View style={styles.modalBackdrop}>
          <Card style={styles.modalCard}>
            <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
              <Text style={styles.h3}>{activeReview?.author.displayName}</Text>
              <Pressable onPress={() => setActiveReviewId(null)}><Feather name="x" size={20} color={colors.ink} /></Pressable>
            </View>
            <Text style={{ fontSize: 12, fontWeight: "700", color: "#9b6b00" }}>★ {activeReview?.rating.toFixed(1)} / 5 · {activeReview?.verifiedPurchase ? "Verified purchase" : "Customer review"}</Text>
            {activeReview?.title ? <Text style={{ fontWeight: "700", fontSize: 16, color: colors.ink }}>{activeReview.title}</Text> : null}
            <ScrollView style={{ maxHeight: 260 }}><Text style={styles.body}>{activeReview?.body}</Text></ScrollView>
            <Button label="Close" variant="ghost" onPress={() => setActiveReviewId(null)} />
          </Card>
        </View>
      </Modal>

      {/* Customer review photo modal */}
      <Modal visible={!!mediaViewerUrl} transparent animationType="fade" onRequestClose={() => setMediaViewerUrl(null)}>
        <View style={styles.lightbox}>
          <Pressable style={styles.lightboxClose} onPress={() => setMediaViewerUrl(null)}><Feather name="x" size={22} color="#fff" /></Pressable>
          {mediaViewerUrl && <Image source={mediaSource(mediaViewerUrl, fallbackImg) ?? fallbackImg} style={{ width: "92%", height: "75%" }} resizeMode="contain" />}
        </View>
      </Modal>

      {/* Write review modal */}
      <Modal visible={writing} transparent animationType="slide" onRequestClose={() => setWriting(false)}>
        <View style={styles.modalBackdrop}>
          <Card style={styles.modalCard}>
            <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
              <Text style={styles.h3}>Review {product.name}</Text>
              <Pressable onPress={() => setWriting(false)}><Feather name="x" size={20} color={colors.ink} /></Pressable>
            </View>
            {session === null ? (
              <View style={{ gap: 10 }}>
                <Text style={styles.body}>Sign in with your email to submit a verified review for a delivered product.</Text>
                <Button label="Sign in" onPress={() => { setWriting(false); router.push("/login"); }} />
              </View>
            ) : (
              <View style={{ gap: 10 }}>
                <View style={{ flexDirection: "row", gap: 8 }}>
                  {[1, 2, 3, 4, 5].map((n) => (
                    <Pressable key={n} onPress={() => setReviewRating(n)} style={[styles.starBtn, reviewRating >= n && { borderColor: "#d9a420", backgroundColor: "#fff8e1" }]}>
                      <Text style={{ color: reviewRating >= n ? "#d9a420" : colors.muted, fontWeight: "700" }}>★ {n}</Text>
                    </Pressable>
                  ))}
                </View>
                <TextInput style={styles.modalInput} placeholder="Review headline (optional)" value={reviewTitle} onChangeText={setReviewTitle} />
                <TextInput style={[styles.modalInput, { height: 96, textAlignVertical: "top", paddingTop: 10 }]} multiline placeholder="Share how this part performs in your build…" value={reviewBody} onChangeText={setReviewBody} />
                {reviewError ? <Text style={{ color: colors.dangerText, fontSize: 12 }}>{reviewError}</Text> : null}
                <Button label={postReview.isPending ? "Submitting…" : "Submit review"} onPress={() => void submitReview()} disabled={postReview.isPending} />
              </View>
            )}
          </Card>
        </View>
      </Modal>
    </StoreScroll>
  );
}

function TaxRow({ label, value }: { label: string; value: string }) {
  return <View style={{ flexDirection: "row", justifyContent: "space-between" }}><Text style={{ fontSize: 12, color: colors.muted }}>{label}</Text><Text style={{ fontSize: 12, fontWeight: "700", color: colors.ink }}>{value}</Text></View>;
}

const styles = StyleSheet.create({
  gallery: { height: 310, borderRadius: 24, backgroundColor: "#e8edf9", alignItems: "center", justifyContent: "center", overflow: "hidden" },
  heart: { position: "absolute", top: 14, right: 14, width: 42, height: 42, borderRadius: 21, backgroundColor: "#fff", alignItems: "center", justifyContent: "center" },
  expandBadge: { position: "absolute", bottom: 14, right: 14, width: 34, height: 34, borderRadius: 17, backgroundColor: "#ffffffdd", alignItems: "center", justifyContent: "center" },
  thumb: { width: 70, height: 70, borderRadius: 12, backgroundColor: "#e8edf9", alignItems: "center", justifyContent: "center", borderWidth: 1, borderColor: "transparent" },
  badge: { backgroundColor: "#fff", borderWidth: 1, borderColor: colors.border, borderRadius: radii.pill, paddingHorizontal: 10, paddingVertical: 3, alignSelf: "flex-start" },
  badgeText: { fontSize: 10, fontWeight: "700", color: colors.plum },
  eyebrow: { fontSize: 10, fontWeight: "700", letterSpacing: 1.4, color: colors.violet, textTransform: "uppercase" },
  title: { fontSize: 34, fontWeight: "700", color: colors.ink, letterSpacing: -1.2, lineHeight: 38 },
  h2: { fontSize: 24, fontWeight: "700", color: colors.ink, letterSpacing: -0.5 },
  h3: { fontSize: 18, fontWeight: "700", color: colors.ink },
  h4: { fontSize: 14, fontWeight: "700", color: colors.ink, marginTop: 6 },
  body: { fontSize: 13, color: colors.muted, lineHeight: 20 },
  taxHead: { fontSize: 10, fontWeight: "700", letterSpacing: 0.8, color: colors.violet, textTransform: "uppercase", marginTop: 4 },
  highlight: { flexDirection: "row", alignItems: "center", gap: 6, backgroundColor: "#fff", borderRadius: radii.md, borderWidth: 1, borderColor: colors.border, paddingHorizontal: 10, paddingVertical: 8 },
  qty: { flexDirection: "row", alignItems: "center", backgroundColor: "#fff", borderWidth: 1, borderColor: colors.border, borderRadius: radii.md },
  qtyBtn: { width: 38, height: 44, alignItems: "center", justifyContent: "center" },
  qtyText: { fontSize: 18, color: colors.ink },
  strip: { backgroundColor: "#fff", borderRadius: radii.xl, borderWidth: 1, borderColor: colors.border, padding: 16, gap: 14 },
  stripItem: { flexDirection: "row", gap: 12, alignItems: "center" },
  tab: { paddingVertical: 9, paddingHorizontal: 14, borderRadius: radii.pill, borderWidth: 1, borderColor: colors.border, backgroundColor: "#fff" },
  tabActive: { backgroundColor: colors.violet, borderColor: colors.violet },
  specRow: { flexDirection: "row", justifyContent: "space-between", gap: 12, padding: 14 },
  distRow: { flexDirection: "row", alignItems: "center", gap: 8 },
  distTrack: { flex: 1, height: 7, borderRadius: 4, backgroundColor: colors.surfaceTint, overflow: "hidden" },
  distFill: { height: "100%", backgroundColor: colors.violet },
  reviewThumb: { width: 64, height: 64, borderRadius: 10, overflow: "hidden", borderWidth: 1, borderColor: colors.border },
  lightbox: { flex: 1, backgroundColor: "#0a1022ee", alignItems: "center", justifyContent: "center", gap: 18, padding: 20 },
  lightboxClose: { position: "absolute", top: 48, right: 20, width: 40, height: 40, borderRadius: 20, backgroundColor: "#ffffff22", alignItems: "center", justifyContent: "center" },
  lightboxNav: { width: 40, height: 40, borderRadius: 20, backgroundColor: "#ffffff22", alignItems: "center", justifyContent: "center" },
  modalBackdrop: { flex: 1, backgroundColor: "#0c072177", justifyContent: "center", padding: 20 },
  modalCard: { gap: 12, maxHeight: "85%" },
  modalInput: { borderWidth: 1, borderColor: colors.border, borderRadius: radii.md, paddingHorizontal: 12, height: 44, fontSize: 14, color: colors.ink, backgroundColor: "#fff" },
  starBtn: { flex: 1, alignItems: "center", paddingVertical: 8, borderRadius: radii.sm, borderWidth: 1, borderColor: colors.border },
});
