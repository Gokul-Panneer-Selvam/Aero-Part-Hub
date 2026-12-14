import type { Product, Review } from "@aeroparthub/types";

/** Mock review set shown on every product page (drones also get customer photos). */
export function buildProductReviews(product: Product): Review[] {
  return [
    {
      id: "review-arjun-mehta", author: "Arjun Mehta", initials: "AM",
      title: "A clean build and flies exactly as expected.",
      body: `The setup notes were clear and the ${product.name} integrated neatly into my build. The team helped me check compatibility before I ordered, and everything arrived carefully packed.`,
      rating: 5, date: "18 Oct 2026", verified: true,
      photos: product.type === "drone" ? [
        { src: "aeroparthub-complete-review-workbench.jpg", alt: "FPV drone set up on a hobby workbench" },
        { src: "aeroparthub-complete-review-field.jpg", alt: "FPV drone ready for a field session" },
        { src: "aeroparthub-complete-review-detail.jpg", alt: "Close-up of the FPV drone camera and frame" },
      ] : [],
    },
    {
      id: "review-sana-kulkarni", author: "Sana Kulkarni", initials: "SK",
      title: "Solid choice for a first serious build.",
      body: "The product information was specific enough to compare parts properly. Performance has been reliable through several weekend sessions.",
      rating: 4.7, date: "04 Oct 2026", verified: true, photos: [],
    },
    {
      id: "review-nikhil-rao", author: "Nikhil Rao", initials: "NR",
      title: "Helpful support and thoughtful packing.",
      body: "I asked a compatibility question before buying and got a clear answer. The product matched the listing and was ready to use after a quick setup.",
      rating: 4.8, date: "26 Sep 2026", verified: true, photos: [],
    },
    {
      id: "review-mira-iyer", author: "Mira Iyer", initials: "MI",
      title: "Exactly what I needed for the workshop.",
      body: "Good build quality and a useful spec sheet. I would have liked a longer cable, but the product itself has worked consistently.",
      rating: 4.6, date: "12 Sep 2026", verified: true, photos: [],
    },
    {
      id: "review-isha-bose", author: "Isha Bose", initials: "IB",
      title: "Well documented and easy to pair.",
      body: "The listed measurements made it easy to confirm fit before ordering. Delivery updates were clear from dispatch through arrival.",
      rating: 4.9, date: "30 Aug 2026", verified: true, photos: [],
    },
  ];
}

export const RATING_DISTRIBUTION = [76, 17, 5, 1, 1];
