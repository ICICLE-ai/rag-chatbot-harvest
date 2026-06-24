import WebSidebar from "@/components/Websidebar";
import { ChatProvider } from "@/context/ChatContext";
import { ThemeProvider, useTheme } from "@/context/ThemeContext";
import * as NavigationBar from 'expo-navigation-bar';
import { Stack } from "expo-router";
import { useEffect, useState } from "react";
import { Platform, View } from "react-native";

const AUTH_ME_URL = "http://localhost:8000/auth/me";
const AUTH_START_URL = "http://localhost:8000/auth/start";

function ThemedApp() {
  const { colors, isDark } = useTheme();
  const [checkingAuth, setCheckingAuth] = useState(Platform.OS === 'web');

  useEffect(() => {
    if (Platform.OS === 'android') {
      NavigationBar.setBackgroundColorAsync(colors.background);
      NavigationBar.setButtonStyleAsync(isDark ? 'light' : 'dark');
    }
  }, [colors.background, isDark]);

  // Web-only: style the scrollbar
  useEffect(() => {
    if (Platform.OS !== 'web') return;
    if (typeof document === 'undefined') return;
    const style = document.createElement('style');
    style.textContent = `
      *::-webkit-scrollbar { width: 8px; height: 8px; }
      *::-webkit-scrollbar-track { background: transparent; }
      *::-webkit-scrollbar-thumb {
        background: #666;
        border-radius: 4px;
      }
      *::-webkit-scrollbar-thumb:hover {
        background: #888;
      }
    `;
    document.head.appendChild(style);
  }, []);

  // Require login on web: check /auth/me, redirect to /auth/start if not logged in
  useEffect(() => {
    if (Platform.OS !== 'web') return;

    fetch(AUTH_ME_URL, { credentials: 'include' })
      .then((res) => res.json())
      .then((data) => {
        if (data.logged_in) {
          setCheckingAuth(false);
        } else {
          window.location.href = AUTH_START_URL;
        }
      })
      .catch(() => {
        window.location.href = AUTH_START_URL;
      });
  }, []);

  // White loading screen so it blends into the TAPIS login page (no dark flash before redirect)
  if (checkingAuth) {
    return (
      <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: '#ffffff' }} />
    );
  }

  if (Platform.OS === 'web') {
    return (
      <View style={{ flex: 1, flexDirection: 'row', backgroundColor: colors.background }}>
        <WebSidebar />
        <View style={{ flex: 1 }}>
          <Stack screenOptions={{ headerShown: false }} />
        </View>
      </View>
    );
  }

  return (
    <View style={{ flex: 1, backgroundColor: colors.background }}>
      <Stack screenOptions={{ headerShown: false }} />
    </View>
  );
}

export default function RootLayout() {
  return (
    <ThemeProvider>
      <ChatProvider>
        <ThemedApp />
      </ChatProvider>
    </ThemeProvider>
  );
}