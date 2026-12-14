/**
 * AeroPartHub design tokens — extracted from the Replit design (`.za` root variables in Application.css).
 * Web uses the CSS variables directly; mobile imports these values.
 */
export const colors = {
  midnight: "#0b1f5c",
  plum: "#12307f",
  violet: "#0b63f6",
  lavender: "#ff5a0a",
  softLavender: "#8fb4ff",
  mist: "#f4f6fc",
  border: "#e3e8f3",
  ink: "#14213d",
  muted: "#5f6b85",
  success: "#397961",
  white: "#ffffff",
  // status pills
  successText: "#34735c",
  successBg: "#e8f4ee",
  warningText: "#93651a",
  warningBg: "#fbf1d9",
  dangerText: "#a0494b",
  dangerBg: "#f9e9e9",
  violetBg: "#eaf1ff",
  // supporting
  navText: "#46506b",
  surfaceTint: "#f8faff",
  heroAccent: "#ff8a4c",
} as const;

export const fonts = {
  /** Body */
  sans: "DM Sans",
  /** Headings / numbers */
  display: "Space Grotesk",
} as const;

export const spacing = { xs: 4, sm: 8, md: 12, lg: 16, xl: 24, xxl: 32 } as const;
export const radii = { sm: 6, md: 9, lg: 14, xl: 18, pill: 999 } as const;

export const fontSizes = { xs: 10, sm: 12, base: 13, md: 14, lg: 18, xl: 24, xxl: 32 } as const;

export const tokens = { colors, fonts, spacing, radii, fontSizes };
export type Tokens = typeof tokens;
