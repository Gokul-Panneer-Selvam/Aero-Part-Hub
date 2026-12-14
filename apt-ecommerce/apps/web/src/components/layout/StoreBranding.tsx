import type { ReactNode } from "react";
export const storeTagline = "Wholesale, unlocked for everyone.";

const downloadLinks = {
  android: "https://example.com/aeroparthub-demo/google-play",
  ios: "https://example.com/aeroparthub-demo/app-store",
} as const;

function DownloadMark({ apple = false }: { apple?: boolean }) {
  return (
    <svg width="23" height="25" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      {apple ? (
        <path d="M17.1 12.5c0-2 1.6-3 1.7-3.1-1-1.5-2.5-1.7-3.1-1.7-1.3-.1-2.5.8-3.2.8-.7 0-1.8-.8-2.9-.8-1.5 0-2.9.9-3.6 2.2-1.5 2.6-.4 6.5 1 8.6.7 1 1.5 2.1 2.6 2.1 1 0 1.4-.7 2.8-.7 1.3 0 1.7.7 2.9.7s1.9-1 2.6-2c.8-1.1 1.1-2.2 1.2-2.3-.1 0-2-.8-2-3.8ZM14.9 6.3c.6-.8 1-1.9.9-3-.9.1-2 .7-2.7 1.5-.6.7-1.1 1.8-1 2.8 1 .1 2.1-.5 2.8-1.3Z" />
      ) : (
        <>
          <path fill="#45c3ed" d="M3 2.5v19L13 12Z" />
          <path fill="#70d49a" d="m3 2.5 12.8 7.1L13 12Z" />
          <path fill="#ffd45d" d="m15.8 9.6 4.3 2.4-4.3 2.4L13 12Z" />
          <path fill="#f17885" d="M3 21.5 15.8 14.4 13 12Z" />
        </>
      )}
    </svg>
  );
}

export function StoreDownloadLinks() {
  const items = [
    { key: "android", label: "Google Play", apple: false },
    { key: "ios", label: "App Store", apple: true },
  ] as const;
  return (
    <div className="za-download-section">
      <strong>Get the AeroPartHub app</strong>
      <div className="za-download-badges">
        {items.map((item) => (
          <a key={item.key} className="za-download-badge" href={downloadLinks[item.key]} target="_blank" rel="noopener noreferrer" aria-label={`Open mock ${item.label} listing`}>
            <DownloadMark apple={item.apple} />
            <span><small>MOCK STORE LINK</small><b>{item.label}</b></span>
          </a>
        ))}
      </div>
    </div>
  );
}

const Glyph = ({ children }: { children: ReactNode }) => (
  <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{children}</svg>
);

const socials: { name: string; icon: ReactNode }[] = [
  { name: "Instagram", icon: <Glyph><rect x="3" y="3" width="18" height="18" rx="5" /><circle cx="12" cy="12" r="4" /><circle cx="17.5" cy="6.5" r=".6" fill="currentColor" /></Glyph> },
  { name: "YouTube", icon: <Glyph><path d="M22 8.5a3 3 0 0 0-2.1-2.1C18 6 12 6 12 6s-6 0-7.9.4A3 3 0 0 0 2 8.5 31 31 0 0 0 1.6 12 31 31 0 0 0 2 15.5a3 3 0 0 0 2.1 2.1C6 18 12 18 12 18s6 0 7.9-.4a3 3 0 0 0 2.1-2.1c.3-1.2.4-2.3.4-3.5s-.1-2.3-.4-3.5Z" /><path d="m10 9 5 3-5 3Z" /></Glyph> },
  { name: "LinkedIn", icon: <Glyph><path d="M16 8a6 6 0 0 1 6 6v7h-4v-7a2 2 0 0 0-4 0v7h-4v-7a6 6 0 0 1 6-6Z" /><rect x="2" y="9" width="4" height="12" /><circle cx="4" cy="4" r="2" /></Glyph> },
  { name: "Facebook", icon: <Glyph><path d="M18 2h-3a5 5 0 0 0-5 5v3H7v4h3v8h4v-8h3l1-4h-4V7a1 1 0 0 1 1-1h3Z" /></Glyph> },
];

export function StoreSocialLinks({ onUnavailable }: { onUnavailable: (name: string) => void }) {
  return (
    <div className="za-social-links" aria-label="Social channels">
      {socials.map(({ name, icon }) => (
        <button type="button" key={name} aria-label={`${name} · demo link not configured`} title={name} onClick={() => onUnavailable(name)}>{icon}</button>
      ))}
    </div>
  );
}
