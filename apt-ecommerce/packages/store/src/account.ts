import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { Address, NotificationChannel, UserProfile } from "@aeroparthub/types";
import { SEED_ADDRESSES, SEED_NOTIFICATION_CHANNEL, SEED_PROFILE } from "@aeroparthub/mock-data";
import { persistStorage, registerPersistedStore } from "./storage";

type AccountState = {
  profile: UserProfile;
  avatar: string | null;
  addresses: Address[];
  notificationChannel: NotificationChannel;
  updateProfile: (profile: UserProfile) => void;
  setAvatar: (dataUrl: string | null) => void;
  /** Adds a new address (id 0) or updates an existing one. Returns the saved address id. */
  saveAddress: (address: Address) => number;
  removeAddress: (id: number) => void;
  setDefaultAddress: (id: number) => void;
  setNotificationChannel: (channel: NotificationChannel) => void;
};

export const useAccountStore = create<AccountState>()(
  persist(
    (set, get) => ({
      profile: SEED_PROFILE,
      avatar: null,
      addresses: SEED_ADDRESSES,
      notificationChannel: SEED_NOTIFICATION_CHANNEL,
      updateProfile: (profile) => set({ profile }),
      setAvatar: (avatar) => set({ avatar }),
      saveAddress: (address) => {
        const isNew = address.id === 0;
        const saved: Address = { ...address, id: isNew ? Date.now() : address.id, isDefault: address.isDefault || get().addresses.length === 0 };
        set((s) => {
          if (saved.isDefault) {
            const others = s.addresses.filter((a) => a.id !== address.id).map((a) => ({ ...a, isDefault: false }));
            return { addresses: [...others, saved] };
          }
          return { addresses: isNew ? [...s.addresses, saved] : s.addresses.map((a) => (a.id === address.id ? saved : a)) };
        });
        return saved.id;
      },
      removeAddress: (id) =>
        set((s) => {
          const removedDefault = s.addresses.some((a) => a.id === id && a.isDefault);
          const remaining = s.addresses.filter((a) => a.id !== id);
          if (removedDefault && remaining.length) remaining[0] = { ...remaining[0], isDefault: true };
          return { addresses: remaining };
        }),
      setDefaultAddress: (id) => set((s) => ({ addresses: s.addresses.map((a) => ({ ...a, isDefault: a.id === id })) })),
      setNotificationChannel: (notificationChannel) => set({ notificationChannel }),
    }),
    { name: "aeroparthub:account", storage: persistStorage(), skipHydration: true },
  ),
);
registerPersistedStore(useAccountStore);

export const emptyAddress = (profile: UserProfile): Address => ({
  id: 0,
  recipient: `${profile.firstName} ${profile.lastName}`,
  phone: profile.mobile,
  line1: "", line2: "", city: "", state: "", postalCode: "",
  type: "Home",
  isDefault: false,
});
