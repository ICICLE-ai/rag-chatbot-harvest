import { useChat } from '@/context/ChatContext';
import { useTheme } from '@/context/ThemeContext';
import { Ionicons } from '@expo/vector-icons';
import { router } from 'expo-router';
import { useState } from 'react';
import { Platform, Text, TouchableOpacity, View } from 'react-native';

type NavItem = {
  icon: keyof typeof Ionicons.glyphMap;
  label: string;
  onPress: () => void;
};

const AUTH_LOGOUT_URL = "http://localhost:8000/auth/logout";

export default function WebSidebar() {
  const [expanded, setExpanded] = useState(false);
  const { startNewChat } = useChat();
  const { colors } = useTheme();

  const navItems: NavItem[] = [
    { icon: 'chatbubble-outline', label: 'Chats', onPress: () => {} },
  ];

  const handleNewChat = () => {
    startNewChat();
    router.push('/');
  };

  const handleLogout = () => {
    if (Platform.OS === 'web' && typeof window !== 'undefined') {
      window.location.href = AUTH_LOGOUT_URL;
    }
  };

  const sidebarWidth = expanded ? 200 : 48;

  return (
    <View style={{
      width: sidebarWidth,
      minWidth: sidebarWidth,
      maxWidth: sidebarWidth,
      flexShrink: 0,
      backgroundColor: colors.background,
      paddingVertical: 8,
      paddingHorizontal: 6,
      borderRightWidth: 1,
      borderRightColor: colors.border,
      gap: 2,
      height: '100%' as any,
      justifyContent: 'space-between',
    }}>
      <View style={{ gap: 2 }}>
        {/* Toggle */}
        <TouchableOpacity
          onPress={() => setExpanded(!expanded)}
          style={{ flexDirection: 'row', alignItems: 'center', padding: 8, gap: 12 }}
        >
          <View style={{ transform: [{ rotate: '90deg' }, { scaleY: -1 }] }}>
            <Ionicons name="browsers-outline" size={16} color={colors.textPrimary} />
          </View>
        </TouchableOpacity>

        {/* New Chat */}
        <TouchableOpacity
          onPress={handleNewChat}
          style={{ flexDirection: 'row', alignItems: 'center', padding: 8, gap: 12 }}
        >
          <Ionicons name="add" size={18} color={colors.textPrimary} />
          {expanded && <Text style={{ color: colors.textPrimary, fontSize: 13 }}>New Chat</Text>}
        </TouchableOpacity>

        {/* Nav Items */}
        {navItems.map((item) => (
          <TouchableOpacity
            key={item.label}
            onPress={item.onPress}
            style={{ flexDirection: 'row', alignItems: 'center', padding: 8, gap: 12 }}
          >
            <Ionicons name={item.icon} size={18} color={colors.textPrimary} />
            {expanded && <Text style={{ color: colors.textPrimary, fontSize: 13 }}>{item.label}</Text>}
          </TouchableOpacity>
        ))}
      </View>

      {/* Logout button at the bottom */}
      <View style={{ borderTopWidth: 1, borderTopColor: colors.border, paddingTop: 8 }}>
        <TouchableOpacity
          onPress={handleLogout}
          style={{ flexDirection: 'row', alignItems: 'center', padding: 8, gap: 12 }}
        >
          <Ionicons name="log-out-outline" size={18} color={colors.textSecondary} />
          {expanded && <Text style={{ color: colors.textSecondary, fontSize: 13 }}>Logout</Text>}
        </TouchableOpacity>
      </View>
    </View>
  );
}