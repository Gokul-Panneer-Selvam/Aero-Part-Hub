import { createHttpApi } from "./http-api";
import type { TokenStore } from "./http-core";
import { createMockApi } from "./mock-api";
import type { ApiClient, ApiMode } from "./types";

export * from "./types";
export * from "./http-core";
export * from "./auth-api";
export * from "./shop-api";
export * from "./account-api";
export { createMockApi, createHttpApi };

/** Pick the implementation from env (`NEXT_PUBLIC_API_MODE` / `EXPO_PUBLIC_API_MODE`). Defaults to http when an API URL is set, else mock. */
export function createApiClient(options: { mode?: string; baseUrl?: string; client?: "web" | "mobile"; appPlatform?: string; appVersion?: string; tokens?: TokenStore; onSignedOut?: () => void } = {}): ApiClient {
  // Explicit mode wins; otherwise a configured API URL means the real backend, and no URL means the in-memory mock.
  const mode: ApiMode = options.mode === "mock" ? "mock" : options.mode === "http" || options.baseUrl ? "http" : "mock";
  return mode === "http" ? createHttpApi(options.baseUrl ?? "", { client: options.client, appPlatform: options.appPlatform, appVersion: options.appVersion, tokens: options.tokens, onSignedOut: options.onSignedOut }) : createMockApi();
}
