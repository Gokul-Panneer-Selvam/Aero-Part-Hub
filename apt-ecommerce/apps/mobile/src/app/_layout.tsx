import { View } from "react-native";
import { useFonts } from "expo-font";
import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { SafeAreaProvider } from "react-native-safe-area-context";
import { colors } from "@aeroparthub/design-tokens";
import { FloatingAssistant } from "@/components/FloatingAssistant";
import { FONT_ASSETS } from "@/components/text";
import { Toast } from "@/components/ui";
import { Providers } from "@/lib/providers";

/**
 * Store screens draw their own chrome (utility bar, header, search, category nav) exactly like the web app,
 * so the native header is off. Admin screens use native headers (see admin/_layout.tsx).
 */
export default function RootLayout() {
  const [fontsLoaded] = useFonts(FONT_ASSETS);
  if (!fontsLoaded) return null;
  return (
    <SafeAreaProvider>
      <Providers>
        <View style={{ flex: 1, backgroundColor: colors.mist }}>
          <StatusBar style="light" />
          <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.mist } }}>
            <Stack.Screen name="login" options={{ presentation: "modal" }} />
            <Stack.Screen name="assistant" options={{ presentation: "modal" }} />
          </Stack>
          <FloatingAssistant />
          <Toast />
        </View>
      </Providers>
    </SafeAreaProvider>
  );
}
