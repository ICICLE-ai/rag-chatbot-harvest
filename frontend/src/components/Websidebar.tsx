import { useChat } from '@/context/ChatContext';
import { useTheme } from '@/context/ThemeContext';
import { Ionicons } from '@expo/vector-icons';
import { router } from 'expo-router';
import { useState } from 'react';
import { Modal, Platform, ScrollView, Text, TextInput, TouchableOpacity, View } from 'react-native';

const AUTH_LOGOUT_URL = `${process.env.EXPO_PUBLIC_API_BASE_URL || 'http://localhost:8000'}/auth/logout`;
const API_BASE_URL = process.env.EXPO_PUBLIC_API_BASE_URL || 'http://localhost:8000';

export default function WebSidebar() {
  const [expanded, setExpanded] = useState(false);
  const [openMenuId, setOpenMenuId] = useState<number | null>(null);
  const [renameModalVisible, setRenameModalVisible] = useState(false);
  const [deleteConfirmVisible, setDeleteConfirmVisible] = useState(false);
  const [selectedChatId, setSelectedChatId] = useState<number | null>(null);
  const [renamingTitle, setRenamingTitle] = useState('');
  const [chatToDelete, setChatToDelete] = useState<any>(null);

  const { startNewChat, chatList, switchToChat, chatId, refreshChatList, userId } = useChat();
  const { colors } = useTheme();

  const handleNewChat = () => {
    startNewChat();
    router.push('/');
  };

  const handleSelectChat = async (id: number) => {
    console.log('[SIDEBAR] Clicked chat:', id);
    await switchToChat(id);
    console.log('[SIDEBAR] switchToChat completed');
    router.push('/');
    setOpenMenuId(null);
  };

  const handleLogout = () => {
    if (Platform.OS === 'web' && typeof window !== 'undefined') {
      window.location.href = AUTH_LOGOUT_URL;
    }
  };

  const handleRenameClick = (chat: any) => {
    setSelectedChatId(chat.id);
    setRenamingTitle(chat.title);
    setRenameModalVisible(true);
    setOpenMenuId(null);
  };

  const handleConfirmRename = async () => {
    if (!selectedChatId || !renamingTitle.trim()) return;

    try {
      const response = await fetch(`${API_BASE_URL}/chats/${selectedChatId}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({ title: renamingTitle.trim() }),
      });

      if (response.ok) {
        setRenameModalVisible(false);
        setSelectedChatId(null);
        setRenamingTitle('');
        await refreshChatList();
      }
    } catch (error) {
      console.error('[RENAME ERROR]', error);
    }
  };

  const handleDeleteClick = (chat: any) => {
    console.log('[DELETE CLICK] Clicked delete for chat:', chat.id, chat.title);
    setOpenMenuId(null);
    setChatToDelete(chat);
    setDeleteConfirmVisible(true);
  };

  const handleConfirmDelete = async (chatIdToDelete: number) => {
    try {
      console.log('[DELETE] Attempting to delete chat:', chatIdToDelete);
      const response = await fetch(`${API_BASE_URL}/chats/${chatIdToDelete}`, {
        method: 'DELETE',
        credentials: 'include',
      });

      console.log('[DELETE] Response status:', response.status);
      console.log('[DELETE] Response ok:', response.ok);

      if (response.ok) {
        console.log('[DELETE] Chat deleted successfully');
        console.log('[DELETE] Current userId:', userId);
        console.log('[DELETE] Calling refreshChatList...');
        
        if (chatId === chatIdToDelete) {
          console.log('[DELETE] Deleted chat was active, starting new chat');
          await startNewChat();
          router.push('/');
        }
        
        console.log('[DELETE] About to refresh chat list');
        await refreshChatList();
        console.log('[DELETE] Chat list refreshed');
      } else {
        const errorText = await response.text();
        console.error('[DELETE ERROR] Response:', errorText);
      }
    } catch (error) {
      console.error('[DELETE ERROR]', error);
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
      <View style={{ flex: 1, gap: 2, position: 'relative' }}>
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

        {/* Recents list */}
        {expanded && chatList.length > 0 && (
          <>
            <Text style={{ color: colors.textSecondary, fontSize: 11, paddingHorizontal: 8, paddingTop: 12, paddingBottom: 4 }}>
              Recents
            </Text>
            <ScrollView style={{ flex: 1 }}>
              {chatList.map((chat) => (
                <View key={chat.id} style={{ marginBottom: 4 }}>
                  <View
                    style={{
                      flexDirection: 'row',
                      alignItems: 'center',
                      padding: 8,
                      borderRadius: 6,
                      backgroundColor: chat.id === chatId ? colors.border : 'transparent',
                      justifyContent: 'space-between',
                    }}
                  >
                    <TouchableOpacity
                      onPress={() => handleSelectChat(chat.id)}
                      style={{ flex: 1 }}
                    >
                      <Text
                        numberOfLines={1}
                        style={{ color: colors.textPrimary, fontSize: 13 }}
                      >
                        {chat.title}
                      </Text>
                    </TouchableOpacity>

                    {/* Three-dot menu button */}
                    <TouchableOpacity
                      onPress={() => setOpenMenuId(openMenuId === chat.id ? null : chat.id)}
                      style={{ padding: 4 }}
                    >
                      <Ionicons name="ellipsis-vertical" size={16} color={colors.textSecondary} />
                    </TouchableOpacity>
                  </View>
                </View>
              ))}
            </ScrollView>
          </>
        )}

        {/* Context Menu Popover - positioned near the clicked button */}
        {openMenuId !== null && (
          <View
            style={{
              position: 'absolute',
              top: 0,
              left: 0,
              right: 0,
              bottom: 0,
              zIndex: 999,
            }}
          >
            <TouchableOpacity
              activeOpacity={1}
              onPress={() => setOpenMenuId(null)}
              style={{
                position: 'absolute',
                top: 0,
                left: 0,
                right: 0,
                bottom: 0,
              }}
            />
            
            <View
              style={{
                position: 'absolute',
                right: 0,
                top: 60 + (chatList.findIndex(c => c.id === openMenuId) * 40),
                backgroundColor: colors.surface,
                borderRadius: 8,
                borderWidth: 1,
                borderColor: colors.border,
                minWidth: 180,
                overflow: 'hidden',
                shadowColor: '#000',
                shadowOffset: { width: 0, height: 4 },
                shadowOpacity: 0.3,
                shadowRadius: 8,
                elevation: 10,
              }}
            >
              <TouchableOpacity
                onPress={() => {
                  const chat = chatList.find(c => c.id === openMenuId);
                  if (chat) handleRenameClick(chat);
                }}
                style={{
                  paddingHorizontal: 16,
                  paddingVertical: 12,
                  flexDirection: 'row',
                  alignItems: 'center',
                  gap: 12,
                }}
              >
                <Ionicons name="pencil" size={16} color={colors.textPrimary} />
                <Text style={{ color: colors.textPrimary, fontSize: 14 }}>Rename</Text>
              </TouchableOpacity>

              <View style={{ height: 1, backgroundColor: colors.border }} />

              <TouchableOpacity
                onPress={() => {
                  const chat = chatList.find(c => c.id === openMenuId);
                  if (chat) handleDeleteClick(chat);
                }}
                style={{
                  paddingHorizontal: 16,
                  paddingVertical: 12,
                  flexDirection: 'row',
                  alignItems: 'center',
                  gap: 12,
                }}
              >
                <Ionicons name="trash" size={16} color="#ef4444" />
                <Text style={{ color: '#ef4444', fontSize: 14 }}>Delete</Text>
              </TouchableOpacity>
            </View>
          </View>
        )}
      </View>

      {/* Rename Modal */}
      <Modal
        visible={renameModalVisible}
        transparent
        animationType="fade"
        onRequestClose={() => setRenameModalVisible(false)}
      >
        <View
          style={{
            flex: 1,
            backgroundColor: 'rgba(0, 0, 0, 0.5)',
            justifyContent: 'center',
            alignItems: 'center',
          }}
        >
          <View
            style={{
              backgroundColor: colors.surface,
              borderRadius: 8,
              padding: 20,
              width: '80%',
              maxWidth: 300,
              gap: 12,
            }}
          >
            <Text style={{ color: colors.textPrimary, fontSize: 16, fontWeight: '600' }}>
              Rename chat
            </Text>
            <TextInput
              value={renamingTitle}
              onChangeText={setRenamingTitle}
              placeholder="Enter new title"
              placeholderTextColor={colors.textSecondary}
              style={{
                borderWidth: 1,
                borderColor: colors.border,
                borderRadius: 6,
                paddingHorizontal: 12,
                paddingVertical: 10,
                color: colors.textPrimary,
                fontSize: 14,
              }}
              autoFocus
            />
            <View style={{ flexDirection: 'row', gap: 10, justifyContent: 'flex-end' }}>
              <TouchableOpacity
                onPress={() => setRenameModalVisible(false)}
                style={{
                  paddingHorizontal: 16,
                  paddingVertical: 10,
                  borderRadius: 6,
                  backgroundColor: colors.border,
                }}
              >
                <Text style={{ color: colors.textPrimary, fontSize: 13 }}>Cancel</Text>
              </TouchableOpacity>
              <TouchableOpacity
                onPress={handleConfirmRename}
                style={{
                  paddingHorizontal: 16,
                  paddingVertical: 10,
                  borderRadius: 6,
                  backgroundColor: '#3b82f6',
                }}
              >
                <Text style={{ color: '#ffffff', fontSize: 13, fontWeight: '600' }}>Rename</Text>
              </TouchableOpacity>
            </View>
          </View>
        </View>
      </Modal>

      {/* Delete Confirmation Modal */}
      <Modal
        visible={deleteConfirmVisible}
        transparent
        animationType="fade"
        onRequestClose={() => setDeleteConfirmVisible(false)}
      >
        <View
          style={{
            flex: 1,
            backgroundColor: 'rgba(0, 0, 0, 0.5)',
            justifyContent: 'center',
            alignItems: 'center',
          }}
        >
          <View
            style={{
              backgroundColor: colors.surface,
              borderRadius: 8,
              padding: 20,
              width: '80%',
              maxWidth: 300,
              gap: 12,
            }}
          >
            <Text style={{ color: colors.textPrimary, fontSize: 16, fontWeight: '600' }}>
              Delete chat?
            </Text>
            <Text style={{ color: colors.textSecondary, fontSize: 14 }}>
              Are you sure you want to delete "{chatToDelete?.title}"? This cannot be undone.
            </Text>
            <View style={{ flexDirection: 'row', gap: 10, justifyContent: 'flex-end' }}>
              <TouchableOpacity
                onPress={() => {
                  setDeleteConfirmVisible(false);
                  setChatToDelete(null);
                }}
                style={{
                  paddingHorizontal: 16,
                  paddingVertical: 10,
                  borderRadius: 6,
                  backgroundColor: colors.border,
                }}
              >
                <Text style={{ color: colors.textPrimary, fontSize: 13 }}>Cancel</Text>
              </TouchableOpacity>
              <TouchableOpacity
                onPress={() => {
                  setDeleteConfirmVisible(false);
                  if (chatToDelete) {
                    handleConfirmDelete(chatToDelete.id);
                  }
                  setChatToDelete(null);
                }}
                style={{
                  paddingHorizontal: 16,
                  paddingVertical: 10,
                  borderRadius: 6,
                  backgroundColor: '#ef4444',
                }}
              >
                <Text style={{ color: '#ffffff', fontSize: 13, fontWeight: '600' }}>Delete</Text>
              </TouchableOpacity>
            </View>
          </View>
        </View>
      </Modal>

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