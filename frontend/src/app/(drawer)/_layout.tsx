import SettingsModal from '@/components/SettingsModal';
import { useChat } from '@/context/ChatContext';
import { useTheme } from '@/context/ThemeContext';
import { Ionicons } from '@expo/vector-icons';
import { DrawerContentScrollView, DrawerItem } from '@react-navigation/drawer';
import { DrawerActions } from '@react-navigation/native';
import { router, useNavigation } from 'expo-router';
import { Drawer } from 'expo-router/drawer';
import { useState } from 'react';
import { Platform, Text, TouchableOpacity, View } from 'react-native';
import { GestureHandlerRootView } from 'react-native-gesture-handler';

function CustomDrawerContent(props: any) {
  const { startNewChat } = useChat();
  const { colors } = useTheme();

  if (Platform.OS === 'web') return null;

  const handleNewChat = () => {
    startNewChat();
    router.push('/');
  };

  return (
    <DrawerContentScrollView
      {...props}
      style={{ backgroundColor: colors.background }}
      contentContainerStyle={{ backgroundColor: colors.background }}
    >
      <DrawerItem
        label="+ New Chat"
        labelStyle={{ color: colors.textPrimary }}
        onPress={handleNewChat}
      />
      <DrawerItem
        label="Chats"
        labelStyle={{ color: colors.textPrimary }}
        icon={({ size }) => <Ionicons name="chatbubble-outline" size={size} color={colors.textPrimary} />}
        onPress={() => {}}
      />
      <DrawerItem
        label="Library"
        labelStyle={{ color: colors.textPrimary }}
        icon={({ size }) => <Ionicons name="library-outline" size={size} color={colors.textPrimary} />}
        onPress={() => {}}
      />
      <DrawerItem
        label="Projects"
        labelStyle={{ color: colors.textPrimary }}
        icon={({ size }) => <Ionicons name="folder-outline" size={size} color={colors.textPrimary} />}
        onPress={() => {}}
      />
      <DrawerItem
        label="Images"
        labelStyle={{ color: colors.textPrimary }}
        icon={({ size }) => <Ionicons name="image-outline" size={size} color={colors.textPrimary} />}
        onPress={() => {}}
      />
      <Text style={{ paddingLeft: 16, paddingTop: 12, color: colors.textSecondary, fontSize: 12 }}>
        Features
      </Text>
      <DrawerItem
        label="Design"
        labelStyle={{ color: colors.textPrimary }}
        icon={({ size }) => <Ionicons name="color-palette-outline" size={size} color={colors.textPrimary} />}
        onPress={() => {}}
      />
    </DrawerContentScrollView>
  );
}

function HamburgerButton() {
  const navigation = useNavigation();
  const { colors } = useTheme();

  if (Platform.OS === 'web') return null;

  return (
    <TouchableOpacity onPress={() => navigation.dispatch(DrawerActions.toggleDrawer())} style={{ marginLeft: 16 }}>
      <Ionicons name="menu-outline" size={24} color={colors.textPrimary} />
    </TouchableOpacity>
  );
}

export default function DrawerLayout() {
  const [settingsVisible, setSettingsVisible] = useState(false);
  const { colors } = useTheme();

  return (
    <GestureHandlerRootView style={{ flex: 1 }}>
      <Drawer
        drawerContent={(props) => <CustomDrawerContent {...props} />}
        screenOptions={{
          drawerType: Platform.OS === 'web' ? 'permanent' : 'front',
          drawerStyle: Platform.OS === 'web'
            ? { display: 'none' as any, width: 0 }
            : { backgroundColor: colors.background },
        }}
      >
        <Drawer.Screen
          name="index"
          options={{
            drawerItemStyle: { display: 'none' },
            headerShown: true,
            headerStyle: { backgroundColor: colors.background },
            headerShadowVisible: false,
            headerTintColor: colors.textPrimary,
            headerTitle: 'Chatbot',
            headerTitleStyle: { fontSize: 17.5, fontWeight: '600', marginLeft: 8 },
            headerLeft: () => <HamburgerButton />,
            headerRight: () => (
              <View style={{ flexDirection: 'row', gap: 12, marginRight: 16 }}>
                <TouchableOpacity onPress={() => setSettingsVisible(true)}>
                  <Ionicons name="settings-outline" size={20} color={colors.textPrimary} />
                </TouchableOpacity>
              </View>
            ),
          }}
        />
      </Drawer>
      <SettingsModal visible={settingsVisible} onClose={() => setSettingsVisible(false)} />
    </GestureHandlerRootView>
  );
}