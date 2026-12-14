import { useMemo } from "react";
import { CATEGORY_BLUEPRINTS, CUSTOMER_CATEGORY_BLUEPRINT_NAMES, LEGACY_CATEGORY_ORDER } from "@aeroparthub/mock-data";
import type { CategoryBlueprint, Product } from "@aeroparthub/types";
import { buildCategorySections, buildNavigationCategories, buildNavigationItems, rankPopularProducts } from "@aeroparthub/utils";
import { useProducts } from "./index";

/** Blueprints in the order the customer storefront shows them. */
export const orderedBlueprints: CategoryBlueprint[] = CUSTOMER_CATEGORY_BLUEPRINT_NAMES
  .map((name) => CATEGORY_BLUEPRINTS.find((b) => b.name === name))
  .filter((b): b is CategoryBlueprint => !!b);

const EMPTY: Product[] = [];

/** Products from the API plus every derived structure both storefronts need (nav, sections, popular). */
export function useStoreCatalog() {
  const { data, isLoading } = useProducts();
  const products = data ?? EMPTY;

  return useMemo(() => {
    const navigation = buildNavigationCategories(products, orderedBlueprints, LEGACY_CATEGORY_ORDER);
    return {
      products,
      isLoading,
      navigation,
      navigationItems: buildNavigationItems(products, navigation),
      categorySections: buildCategorySections(products, orderedBlueprints, LEGACY_CATEGORY_ORDER),
      popularProducts: rankPopularProducts(products),
    };
  }, [products, isLoading]);
}
