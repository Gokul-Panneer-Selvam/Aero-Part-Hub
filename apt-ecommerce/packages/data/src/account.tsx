import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { AddressInput, PaymentProof } from "@aeroparthub/api-client";
import { useApi } from "./index";
import { shopKeys } from "./shop";

export const accountKeys = {
  profile: ["account", "profile"] as const,
  addresses: ["account", "addresses"] as const,
  orders: ["account", "orders"] as const,
  order: (n: string) => ["account", "order", n] as const,
};

export const useProfile = (enabled = true) => { const { account } = useApi(); return useQuery({ queryKey: accountKeys.profile, queryFn: () => account.getProfile(), enabled }); };
export const useAddresses = (enabled = true) => { const { account } = useApi(); return useQuery({ queryKey: accountKeys.addresses, queryFn: () => account.listAddresses(), enabled }); };

export function useAddressMutations() {
  const { account } = useApi();
  const qc = useQueryClient();
  const refresh = () => qc.invalidateQueries({ queryKey: accountKeys.addresses });
  return {
    add: useMutation({ mutationFn: (a: AddressInput) => account.addAddress(a), onSuccess: refresh }),
    update: useMutation({ mutationFn: (v: { id: string; patch: Partial<AddressInput> }) => account.updateAddress(v.id, v.patch), onSuccess: refresh }),
    remove: useMutation({ mutationFn: (id: string) => account.deleteAddress(id), onSuccess: refresh }),
  };
}

export function useCheckoutPreview(input: { shippingAddressId?: string; billingAddressId?: string; gstin?: string; couponCode?: string }) {
  const { account } = useApi();
  return useQuery({
    queryKey: ["account", "preview", input],
    queryFn: () => account.previewCheckout({ ...input, shippingAddressId: input.shippingAddressId! }),
    enabled: !!input.shippingAddressId,
    staleTime: 0,
    retry: false,
  });
}

/** Place the order, then (on success) refresh the cart and order list; the caller starts the payment with the returned order number. */
export function usePlaceCustomerOrder() {
  const { account } = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (v: { input: Parameters<typeof account.placeOrder>[0]; idempotencyKey: string }) => account.placeOrder(v.input, v.idempotencyKey),
    onSuccess: () => { qc.invalidateQueries({ queryKey: shopKeys.cart }); qc.invalidateQueries({ queryKey: accountKeys.orders }); },
  });
}
export const useStartPayment = () => { const { account } = useApi(); return useMutation({ mutationFn: (orderNumber: string) => account.startPayment(orderNumber) }); };
export function useVerifyPayment() {
  const { account } = useApi();
  const qc = useQueryClient();
  return useMutation({ mutationFn: (v: { paymentId: string; proof: PaymentProof }) => account.verifyPayment(v.paymentId, v.proof), onSuccess: () => qc.invalidateQueries({ queryKey: accountKeys.orders }) });
}

export function useMyOrders(enabled = true) {
  const { account } = useApi();
  return useQuery({ queryKey: accountKeys.orders, queryFn: async () => (await account.listOrders()).data ?? [], enabled });
}
export const useMyOrder = (orderNumber: string | undefined) => {
  const { account } = useApi();
  return useQuery({ queryKey: accountKeys.order(orderNumber ?? ""), queryFn: () => account.getOrder(orderNumber!), enabled: !!orderNumber });
};
export const useRaiseOrderTicket = () => { const { account } = useApi(); return useMutation({ mutationFn: (v: { orderNumber: string; message: string }) => account.raiseOrderTicket(v.orderNumber, v.message) }); };
export function useCancelOrder() {
  const { account } = useApi();
  const qc = useQueryClient();
  return useMutation({ mutationFn: (v: { orderNumber: string; reason: string }) => account.cancelOrder(v.orderNumber, v.reason), onSuccess: (o) => { qc.invalidateQueries({ queryKey: accountKeys.orders }); qc.setQueryData(accountKeys.order(o.orderNumber), o); } });
}

/** The signed-in user (`null` when signed out). The refresh cookie is swapped for an access token on page start by `Providers`. */
export function useCustomerSession() {
  const { auth } = useApi();
  return useQuery({ queryKey: ["auth", "session"], queryFn: () => auth.session(), staleTime: 30_000 });
}

export function useUpdateProfile() {
  const { account } = useApi();
  const qc = useQueryClient();
  return useMutation({ mutationFn: (patch: Parameters<typeof account.updateProfile>[0]) => account.updateProfile(patch), onSuccess: () => { qc.invalidateQueries({ queryKey: accountKeys.profile }); qc.invalidateQueries({ queryKey: ["auth", "session"] }); } });
}
export const useChangePassword = () => { const { account } = useApi(); return useMutation({ mutationFn: (v: { current: string | null; next: string }) => account.changePassword(v.current, v.next) }); };
