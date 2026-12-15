import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(__dirname, "../..");

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // Shared workspace packages ship TypeScript source (no build step).
  transpilePackages: [
    "@aeroparthub/types",
    "@aeroparthub/utils",
    "@aeroparthub/mock-data",
    "@aeroparthub/api-client",
    "@aeroparthub/data",
    "@aeroparthub/store",
    "@aeroparthub/design-tokens",
  ],
  turbopack: {
    root: repoRoot,
    resolveAlias: {
      "@aeroparthub/types": "../../packages/types/src/index.ts",
      "@aeroparthub/utils": "../../packages/utils/src/index.ts",
      "@aeroparthub/mock-data": "../../packages/mock-data/src/index.ts",
      "@aeroparthub/api-client": "../../packages/api-client/src/index.ts",
      "@aeroparthub/data": "../../packages/data/src/index.tsx",
      "@aeroparthub/store": "../../packages/store/src/index.ts",
      "@aeroparthub/design-tokens": "../../packages/design-tokens/src/index.ts",
    },
  },
};

export default nextConfig;
