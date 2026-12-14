"use client";

import { useEffect, useState, type ReactNode } from "react";
import { createApiClient } from "@aeroparthub/api-client";
import { ApiProvider, QueryClient, QueryClientProvider } from "@aeroparthub/data";
import { configureStoreStorage, rehydrateStores } from "@aeroparthub/store";

const api = createApiClient({ mode: process.env.NEXT_PUBLIC_API_MODE, baseUrl: process.env.NEXT_PUBLIC_API_URL, client: "web" });

if (typeof window !== "undefined") {
  try {
    configureStoreStorage(window.localStorage);
  } catch {
    // Storage can be blocked (private mode); the session just won't persist.
  }
}

export function Providers({ children }: { children: ReactNode }) {
  const [queryClient] = useState(() => new QueryClient({ defaultOptions: { queries: { refetchOnWindowFocus: false } } }));
  useEffect(() => {
    void rehydrateStores();
    // After a reload the in-memory access token is gone: trade the HttpOnly refresh cookie for a new one (no-op in mock mode).
    void api.auth.restore().catch(() => undefined);
  }, []);
  return (
    <QueryClientProvider client={queryClient}>
      <ApiProvider client={api}>{children}</ApiProvider>
    </QueryClientProvider>
  );
}
