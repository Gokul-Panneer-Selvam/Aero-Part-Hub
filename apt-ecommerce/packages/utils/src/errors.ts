/** Turning what the API throws (`ApiError` from @aeroparthub/api-client) into text a customer or staff member can act on. */

type ApiErrorLike = { status?: number; code?: string; message?: string; details?: unknown; requestId?: string };
type Detail = { field?: string; code?: string; message?: string };

/** Friendly wording for codes the UI meets often; anything else shows the server's own message (which is safe to show). */
const FRIENDLY: Record<string, string> = {
  RATE_LIMITED: "Too many attempts. Please wait a moment and try again.",
  SERVICE_UNAVAILABLE: "The store is being updated. Please try again in a few minutes.",
  UPSTREAM_UNAVAILABLE: "A service we depend on is unavailable. Please try again.",
  UPSTREAM_TIMEOUT: "That took too long. Please try again.",
  PAYMENT_PROVIDER_UNAVAILABLE: "The payment service is unavailable. You have not been charged; please try again.",
  PAYMENT_PROVIDER_TIMEOUT: "The payment service did not answer in time. Check your orders before paying again.",
  PRECONDITION_FAILED: "Someone else changed this record. Reload and try again.",
  FORBIDDEN_ORIGIN: "This site is not allowed to use the store service.",
  TOKEN_EXPIRED: "Your session ended. Please sign in again.",
  UNAUTHORIZED: "Please sign in to continue.",
  FORBIDDEN: "You do not have permission to do this.",
  CART_CHANGED: "Something in your cart changed. Review it and try again.",
  STOCK_UNAVAILABLE: "Some items are no longer available in the quantity you chose.",
  PRICE_CHANGED: "A price changed while you were checking out. Review the new total.",
};

const isApiError = (e: unknown): e is ApiErrorLike => typeof e === "object" && e !== null && ("code" in e || "status" in e);

/** One line for a toast or an error banner. Unexpected failures (5xx / network) also carry the request id so support can find the log. */
export function errorMessage(error: unknown, fallback = "Something went wrong. Please try again."): string {
  if (!isApiError(error)) return error instanceof Error && error.message ? error.message : fallback;
  const base = (error.code && FRIENDLY[error.code]) || error.message || fallback;
  const unexpected = (error.status ?? 0) >= 500 || error.code === "INTERNAL_ERROR";
  return unexpected && error.requestId ? `${base} (reference ${error.requestId})` : base;
}

/** `{ email: "That code is not correct." }` from a validation error's `details`, for showing messages next to form fields. */
export function fieldErrors(error: unknown): Record<string, string> {
  if (!isApiError(error) || !Array.isArray(error.details)) return {};
  const out: Record<string, string> = {};
  for (const d of error.details as Detail[]) if (d.field && d.message && !out[d.field]) out[d.field] = d.message;
  return out;
}

/** True for failures the app should handle globally rather than inside a form. */
export const isUpdateRequired = (error: unknown) => isApiError(error) && error.status === 426;
export const isMaintenance = (error: unknown) => isApiError(error) && error.status === 503;
export const isRecordChanged = (error: unknown) => isApiError(error) && error.status === 412;
