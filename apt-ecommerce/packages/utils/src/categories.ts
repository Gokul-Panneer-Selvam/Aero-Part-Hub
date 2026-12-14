import type { CategoryBlueprint, CategorySection, NavigationCategory, Product } from "@aeroparthub/types";
import { getCategoryDescription, getProductCategoryPath, getProductSubcategory, getTopLevelCategory } from "./product";

/** Order used for categories that exist in the catalogue but have no blueprint. */
function legacyOrder(order: string[]) {
  return (first: string, second: string) => {
    const a = order.indexOf(first);
    const b = order.indexOf(second);
    if (a < 0 && b < 0) return first.localeCompare(second);
    if (a < 0) return 1;
    if (b < 0) return -1;
    return a - b;
  };
}

export function buildNavigationCategories(products: Product[], blueprints: CategoryBlueprint[], order: string[]): NavigationCategory[] {
  const map = new Map<string, Set<string>>();
  products.forEach((product) => {
    const path = getProductCategoryPath(product);
    const top = path[0];
    if (!top) return;
    if (!map.has(top)) map.set(top, new Set());
    const sub = path.slice(1).join(" / ");
    if (sub) map.get(top)!.add(sub);
  });
  const blueprintNames = new Set(blueprints.map((b) => b.name));
  const dynamic = [...map.entries()]
    .filter(([name]) => name !== "Motors" && !blueprintNames.has(name))
    .sort(([a], [b]) => legacyOrder(order)(a, b))
    .map(([name, children]) => ({ name, categoryName: name, subcategories: [...children].sort((a, b) => a.localeCompare(b)) }));
  return [
    ...blueprints.map((b) => ({ name: b.name, categoryName: b.name, subcategories: b.children.map((c) => `${c.group} / ${c.label}`) })),
    ...dynamic,
  ];
}

/** Adds the "Deals" shortcut when any product is discounted. */
export function buildNavigationItems(products: Product[], navigation: NavigationCategory[]): NavigationCategory[] {
  const items = [...navigation];
  if (products.some((p) => p.original) && !items.some((i) => i.name === "Deals" || i.categoryName === "Life's Deals")) {
    items.push({ name: "Deals", categoryName: "Life's Deals", subcategories: [] });
  }
  return items;
}

export function buildCategorySections(products: Product[], blueprints: CategoryBlueprint[], order: string[]): CategorySection[] {
  const blueprintNames = new Set(blueprints.map((b) => b.name));
  const blueprintSections: CategorySection[] = blueprints.map((blueprint) => {
    const sectionProducts = products.filter((p) => {
      const top = getTopLevelCategory(p);
      return top === blueprint.name || (blueprint.name === "Brushless Motors" && top === "Motors");
    });
    const items = blueprint.children.map((child) => ({
      key: `${child.group}-${child.label}`,
      group: child.group,
      label: child.label,
      subcategory: `${child.group} / ${child.label}`,
      product: sectionProducts.find((p) => getProductSubcategory(p) === `${child.group} / ${child.label}`),
    }));
    const observed = [...new Set(sectionProducts.map(getProductSubcategory).filter(Boolean))]
      .filter((path) => !items.some((i) => i.subcategory === path))
      .map((path) => ({
        key: `catalogue-${path}`, group: "Catalogue", label: path, subcategory: path,
        product: sectionProducts.find((p) => getProductSubcategory(p) === path),
      }));
    return { ...blueprint, type: blueprint.visualType, products: sectionProducts, items: [...items, ...observed] };
  });

  const dynamicNames = [...new Set(products.map(getTopLevelCategory))]
    .filter((name) => name !== "Motors" && !blueprintNames.has(name))
    .sort(legacyOrder(order));
  const dynamicSections: CategorySection[] = dynamicNames.map((name) => {
    const sectionProducts = products.filter((p) => getTopLevelCategory(p) === name);
    const type = sectionProducts[0]?.type ?? "module";
    return {
      name, type, visualType: type, description: getCategoryDescription(type), products: sectionProducts,
      specifications: [...new Set(sectionProducts.flatMap((p) => p.specs.map(([label]) => label)))],
      units: "", filters: [],
      items: sectionProducts.map((product) => ({ key: `product-${product.id}`, group: "Available product", label: product.name, product, subcategory: "" })),
    };
  });
  return [...blueprintSections, ...dynamicSections];
}
