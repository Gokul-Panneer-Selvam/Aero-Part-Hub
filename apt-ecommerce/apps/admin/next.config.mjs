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
};

export default nextConfig;
