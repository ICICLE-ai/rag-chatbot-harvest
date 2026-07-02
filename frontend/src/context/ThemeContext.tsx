import AsyncStorage from '@react-native-async-storage/async-storage';
import { createContext, ReactNode, useContext, useEffect, useState } from 'react';
import { useColorScheme } from 'react-native';

export type ThemeMode = 'light' | 'dark' | 'system';

export type ThemeColors = {
  background: string;
  surface: string;
  surfaceRaised: string;
  border: string;
  borderStrong: string;
  disabled: string;
  textPrimary: string;
  textSecondary: string;
  textMuted: string;
  placeholder: string;
  brand: string;
  onBrand: string;
};

const darkColors: ThemeColors = {
  background: '#111111',
  surface: '#1a1a1a',
  surfaceRaised: '#1e1e1e',
  border: '#333333',
  borderStrong: '#444444',
  disabled: '#555555',
  textPrimary: '#ffffff',
  textSecondary: '#888888',
  textMuted: '#666666',
  placeholder: '#666666',
  brand: '#2e7d32',
  onBrand: '#ffffff',
};

const lightColors: ThemeColors = {
  background: '#ffffff',
  surface: '#f2f2f2',
  surfaceRaised: '#e8e8e8',
  border: '#dddddd',
  borderStrong: '#cccccc',
  disabled: '#bbbbbb',
  textPrimary: '#111111',
  textSecondary: '#666666',
  textMuted: '#999999',
  placeholder: '#999999',
  brand: '#2e7d32',
  onBrand: '#ffffff',
};

const STORAGE_KEY = 'theme_mode';

type ThemeContextType = {
  mode: ThemeMode;
  setMode: (mode: ThemeMode) => void;
  colors: ThemeColors;
  isDark: boolean;
};

const ThemeContext = createContext<ThemeContextType | undefined>(undefined);

export function ThemeProvider({ children }: { children: ReactNode }) {
  const systemScheme = useColorScheme();
  const [mode, setModeState] = useState<ThemeMode>('system');

  useEffect(() => {
    AsyncStorage.getItem(STORAGE_KEY).then((saved) => {
      if (saved === 'light' || saved === 'dark' || saved === 'system') {
        setModeState(saved);
      }
    });
  }, []);

  const setMode = (newMode: ThemeMode) => {
    setModeState(newMode);
    AsyncStorage.setItem(STORAGE_KEY, newMode);
  };

  const resolvedScheme = mode === 'system' ? (systemScheme ?? 'dark') : mode;
  const isDark = resolvedScheme === 'dark';
  const colors = isDark ? darkColors : lightColors;

  return (
    <ThemeContext.Provider value={{ mode, setMode, colors, isDark }}>
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme() {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error('useTheme must be used within a ThemeProvider');
  }
  return context;
}