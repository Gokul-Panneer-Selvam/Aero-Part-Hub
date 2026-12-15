/**
 * HTTP core for the real backend: response envelope, X-Api-Key, X-Request-Id, bearer access token and refresh on 401.
 * Framework-free (fetch only) so web, admin and mobile share it.
 */

/** What every /api/v1 response looks like (HTTP status travels separately). */
export type ApiEnvelope<T> = {
  success: boolean;
  message: string;
  data: T | null;
  meta: { timestamp: string; requestId: string; pagination?: Pagination; [extra: string]: unknown };
  error: { code: string; message: string; details?: unknown; [extra: string]: unknown } | null;
};

export type Pagination = { limit: number; nextCursor: string | null; hasMore: boolean; total?: number; totalIsEstimate?: boolean };

/** The login / refresh payload (`data` of the envelope). */
export type TokenPair = {
  realm: "customer" | "staff";
  expiresAt: string;
  accessToken: string;
  refreshToken: string;
  tokenType: "Bearer";
  /** seconds the access token is valid */
  expiresIn: number;
};

/** What every file endpoint answers: the file itself is in object storage; open `url` to download it (valid until `expiresAt`). */
export type FileLink = { url: string; filename: string; contentType: string; sizeBytes: number; expiresAt: string };

/** Browser: start the download of a file link. (Mobile: pass the link to Linking.openURL / expo-file-system instead.) */
export function openFileLink(link: FileLink): void {
  const a = document.createElement("a");
  a.href = link.url;
  a.download = link.filename;
  a.rel = "noopener";
  document.body.appendChild(a);
  a.click();
  a.remove();
}

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details?: unknown,
    public requestId?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/** Where tokens live. Web/admin: access token in memory (the refresh token is an HttpOnly cookie, so it is never stored here).
 *  Mobile: provide a store backed by expo-secure-store for both tokens. */
export interface TokenStore {
  getAccess(): string | null;
  getRefresh(): string | null;
  set(pair: { accessToken: string; refreshToken?: string | null } | null): void | Promise<void>;
}

export function memoryTokenStore(): TokenStore {
  let access: string | null = null;
  let refresh: string | null = null;
  return {
    getAccess: () => access,
    getRefresh: () => refresh,
    set: (p) => {
      access = p?.accessToken ?? null;
      refresh = p ? (p.refreshToken ?? null) : null;
    },
  };
}

export type HttpOptions = {
  baseUrl: string;
  tokens?: TokenStore;
  /** "web" keeps the refresh token in an HttpOnly cookie (credentials: include); "mobile" sends it in the body. */
  client?: "web" | "mobile";
  /** Mobile only: sent as X-App-Platform ("ios" | "android") and X-App-Version on every call so the backend can answer 426 for old builds. */
  appPlatform?: string;
  appVersion?: string;
  onSignedOut?: () => void;
  fetchImpl?: typeof fetch;
};

/** A fresh key for one user action; keep it until that action succeeds or is abandoned. */
export const newIdempotencyKey = () => (typeof crypto !== "undefined" && "randomUUID" in crypto ? crypto.randomUUID() : `idem_${Math.random().toString(36).slice(2)}${Date.now().toString(36)}`);

const newRequestId = () => `req_${Math.random().toString(36).slice(2, 12)}${Date.now().toString(36)}`;

export function createHttp(opts: HttpOptions) {
  const base = opts.baseUrl.replace(/\/$/, "");
  const tokens = opts.tokens ?? memoryTokenStore();
  const client = opts.client ?? "web";
  const doFetch = opts.fetchImpl ?? ((...a: Parameters<typeof fetch>) => fetch(...a));
  let refreshing: Promise<boolean> | null = null; // one refresh at a time; concurrent 401s wait for it

  async function raw(path: string, init: RequestInit & { json?: unknown; auth?: boolean } = {}): Promise<{ status: number; body: ApiEnvelope<any> | null; headers: Headers }> {
    const headers = new Headers(init.headers);
    headers.set("Accept", "application/json");
    headers.set("X-Request-Id", newRequestId());
    if (client === "mobile") {
      headers.set("X-Client", "mobile");
      if (opts.appPlatform) headers.set("X-App-Platform", opts.appPlatform);
      if (opts.appVersion) headers.set("X-App-Version", opts.appVersion);
    }
    const access = tokens.getAccess();
    if (init.auth !== false && access) headers.set("Authorization", `Bearer ${access}`);
    let body = init.body;
    if (init.json !== undefined) {
      headers.set("Content-Type", "application/json");
      body = JSON.stringify(init.json);
    }
    const res = await doFetch(base + path, { ...init, headers, body, credentials: client === "web" ? "include" : "omit" });
    const parsed = res.status === 204 || !res.headers.get("content-type")?.includes("json") ? null : ((await res.json()) as ApiEnvelope<any>);
    return { status: res.status, body: parsed, headers: res.headers };
  }

  function unwrap<T>(r: { status: number; body: ApiEnvelope<T> | null; headers: Headers }): ApiEnvelope<T> {
    if (r.status >= 400 || (r.body && !r.body.success)) {
      const e = r.body?.error;
      throw new ApiError(r.status, e?.code ?? "HTTP_ERROR", r.body?.message ?? `Request failed (${r.status})`, e?.details, r.body?.meta?.requestId ?? r.headers.get("X-Request-Id") ?? undefined);
    }
    return r.body ?? { success: true, message: "", data: null, meta: { timestamp: "", requestId: "" }, error: null };
  }

  async function refresh(): Promise<boolean> {
    refreshing ??= (async () => {
      try {
        const refreshToken = tokens.getRefresh();
        if (client === "mobile" && !refreshToken) return false;
        const r = await raw("/auth/refresh", { method: "POST", auth: false, json: client === "mobile" ? { refreshToken } : undefined });
        if (r.status !== 200 || !r.body?.data) return false;
        const pair = r.body.data as TokenPair;
        await tokens.set({ accessToken: pair.accessToken, refreshToken: client === "mobile" ? pair.refreshToken : null });
        return true;
      } finally {
        setTimeout(() => (refreshing = null), 0);
      }
    })();
    return refreshing;
  }

  /** One call. On 401 token_expired (or token_invalid with a refresh token available) it refreshes once and retries once. */
  async function request<T>(path: string, init: RequestInit & { json?: unknown; auth?: boolean } = {}): Promise<ApiEnvelope<T>> {
    let r = await raw(path, init);
    const code = r.body?.error?.code;
    if (r.status === 401 && init.auth !== false && (code === "TOKEN_EXPIRED" || code === "TOKEN_INVALID" || code === "UNAUTHORIZED") && (await refresh())) r = await raw(path, init);
    if (r.status === 401 && init.auth !== false && tokens.getAccess() && ["TOKEN_EXPIRED", "TOKEN_INVALID", "REFRESH_TOKEN_INVALID", "REFRESH_TOKEN_REUSED"].includes(r.body?.error?.code ?? "")) {
      await tokens.set(null);
      opts.onSignedOut?.();
    }
    return unwrap<T>(r);
  }

  /** Like `request`, but also hands back the response headers (e.g. `ETag` to send later as `If-Match`). */
  async function requestFull<T>(path: string, init: RequestInit & { json?: unknown; auth?: boolean } = {}) {
    let r = await raw(path, init);
    const code = r.body?.error?.code;
    if (r.status === 401 && init.auth !== false && (code === "TOKEN_EXPIRED" || code === "TOKEN_INVALID" || code === "UNAUTHORIZED") && (await refresh())) r = await raw(path, init);
    return { envelope: unwrap<T>(r), headers: r.headers, etag: r.headers.get("ETag") };
  }

  const data = async <T>(path: string, init?: RequestInit & { json?: unknown; auth?: boolean }) => (await request<T>(path, init)).data as T;

  async function streamSse(
    path: string,
    init: RequestInit & { json?: unknown; auth?: boolean } = {},
    onEvent: (event: string, data: unknown) => void,
  ): Promise<void> {
    const open = async () => {
      const headers = new Headers(init.headers);
      headers.set("Accept", "text/event-stream");
      headers.set("X-Request-Id", newRequestId());
      if (client === "mobile") {
        headers.set("X-Client", "mobile");
        if (opts.appPlatform) headers.set("X-App-Platform", opts.appPlatform);
        if (opts.appVersion) headers.set("X-App-Version", opts.appVersion);
      }
      const access = tokens.getAccess();
      if (init.auth !== false && access) headers.set("Authorization", `Bearer ${access}`);
      let body = init.body;
      if (init.json !== undefined) {
        headers.set("Content-Type", "application/json");
        body = JSON.stringify(init.json);
      }
      return doFetch(base + path, { ...init, headers, body, credentials: client === "web" ? "include" : "omit" });
    };

    let res = await open();
    if (res.status === 401 && init.auth !== false && (await refresh())) res = await open();
    if (!res.ok) {
      const parsed = res.headers.get("content-type")?.includes("json") ? ((await res.json()) as ApiEnvelope<any>) : null;
      const e = parsed?.error;
      throw new ApiError(res.status, e?.code ?? "HTTP_ERROR", parsed?.message ?? `Request failed (${res.status})`, e?.details, parsed?.meta?.requestId ?? res.headers.get("X-Request-Id") ?? undefined);
    }
    if (!res.body) throw new Error("Streaming response body is unavailable.");

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    const dispatchFrame = (rawFrame: string) => {
      if (!rawFrame.trim()) return;
      let eventName = "message";
      const dataLines: string[] = [];
      for (const line of rawFrame.split("\n")) {
        if (line.startsWith("event:")) eventName = line.slice(6).trim();
        else if (line.startsWith("data:")) dataLines.push(line.slice(5).trimStart());
      }
      if (!dataLines.length) return;
      onEvent(eventName, JSON.parse(dataLines.join("\n")));
    };

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");
      let sep: number;
      while ((sep = buffer.indexOf("\n\n")) !== -1) {
        const frame = buffer.slice(0, sep);
        buffer = buffer.slice(sep + 2);
        dispatchFrame(frame);
      }
    }
    buffer += decoder.decode().replace(/\r\n/g, "\n");
    if (buffer.trim()) dispatchFrame(buffer);
  }

  return {
    request,
    streamSse,
    data,
    requestFull,
    /** GET an endpoint that answers with a file link (invoice, report, export) and start the download. */
    async download(path: string) {
      const link = await data<FileLink>(path);
      openFileLink(link);
      return link;
    },
    get: <T>(path: string) => data<T>(path),
    /** `idempotencyKey`: pass one stable key per user action (checkout / place order) so a retry cannot create a second order. */
    post: <T>(path: string, json?: unknown, extra?: { idempotencyKey?: string; headers?: HeadersInit }) =>
      data<T>(path, { method: "POST", json, headers: { ...(extra?.headers as Record<string, string> | undefined), ...(extra?.idempotencyKey ? { "Idempotency-Key": extra.idempotencyKey } : {}) } }),
    /** `ifMatch`: the ETag (version) of the record being edited, so a concurrent change answers 412 instead of being overwritten. */
    put: <T>(path: string, json?: unknown, extra?: { ifMatch?: string | number }) => data<T>(path, { method: "PUT", json, headers: extra?.ifMatch !== undefined ? { "If-Match": String(extra.ifMatch) } : undefined }),
    patch: <T>(path: string, json?: unknown, extra?: { ifMatch?: string | number }) => data<T>(path, { method: "PATCH", json, headers: extra?.ifMatch !== undefined ? { "If-Match": String(extra.ifMatch) } : undefined }),
    delete: <T>(path: string) => data<T>(path, { method: "DELETE" }),
    /** Upload one file as the raw request body (the backend sniffs the real type; `contentType` is only a hint). */
    postRaw: <T>(path: string, file: Blob, contentType = "application/octet-stream") => data<T>(path, { method: "POST", body: file, headers: { "Content-Type": contentType } }),
    tokens,
    /** Store the tokens from a login/refresh response. */
    async accept(pair: TokenPair) {
      await tokens.set({ accessToken: pair.accessToken, refreshToken: client === "mobile" ? pair.refreshToken : null });
    },
    async signOut() {
      try {
        await request("/auth/logout", { method: "POST" });
      } finally {
        await tokens.set(null);
      }
    },
    refresh,
  };
}

export type Http = ReturnType<typeof createHttp>;
