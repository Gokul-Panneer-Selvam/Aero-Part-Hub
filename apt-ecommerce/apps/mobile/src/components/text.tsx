import { StyleSheet, Text as RNText, TextInput as RNTextInput, type TextInputProps, type TextProps } from "react-native";

/**
 * Brand typography (same fonts as the web app): DM Sans for body text, Space Grotesk for headings.
 * Android can't pick a weight from a family, so each weight maps to its own font file.
 */
export const FONT_ASSETS = {
  DMSans_400Regular: require("@expo-google-fonts/dm-sans/400Regular/DMSans_400Regular.ttf"),
  DMSans_500Medium: require("@expo-google-fonts/dm-sans/500Medium/DMSans_500Medium.ttf"),
  DMSans_600SemiBold: require("@expo-google-fonts/dm-sans/600SemiBold/DMSans_600SemiBold.ttf"),
  DMSans_700Bold: require("@expo-google-fonts/dm-sans/700Bold/DMSans_700Bold.ttf"),
  SpaceGrotesk_500Medium: require("@expo-google-fonts/space-grotesk/500Medium/SpaceGrotesk_500Medium.ttf"),
  SpaceGrotesk_600SemiBold: require("@expo-google-fonts/space-grotesk/600SemiBold/SpaceGrotesk_600SemiBold.ttf"),
  SpaceGrotesk_700Bold: require("@expo-google-fonts/space-grotesk/700Bold/SpaceGrotesk_700Bold.ttf"),
};

const DM: Record<string, string> = { "400": "DMSans_400Regular", "500": "DMSans_500Medium", "600": "DMSans_600SemiBold", "700": "DMSans_700Bold" };
const SG: Record<string, string> = { "400": "SpaceGrotesk_500Medium", "500": "SpaceGrotesk_500Medium", "600": "SpaceGrotesk_600SemiBold", "700": "SpaceGrotesk_700Bold" };

function weightOf(value: unknown) {
  const n = value === "bold" ? 700 : Number(value ?? 400);
  return n >= 700 ? "700" : n >= 600 ? "600" : n >= 500 ? "500" : "400";
}

export function Text({ style, ...props }: TextProps) {
  const flat = StyleSheet.flatten(style) ?? {};
  const weight = weightOf(flat.fontWeight);
  const display = (flat.fontSize ?? 14) >= 18 && Number(weight) >= 600;
  const fontFamily = flat.fontFamily ?? (display ? SG[weight] : DM[weight]);
  return <RNText {...props} style={[style, { fontFamily, fontWeight: "normal" }]} />;
}

export function TextInput({ style, ...props }: TextInputProps) {
  return <RNTextInput placeholderTextColor="#888d98" {...props} style={[style, { fontFamily: DM["400"] }]} />;
}
