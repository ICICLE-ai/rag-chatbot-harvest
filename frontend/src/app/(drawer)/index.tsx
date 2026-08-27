import ConnectionModal from '@/components/ConnectionModal';
import MessageActions from '@/components/MessageActions';
import UserMessageActions from '@/components/UserMessageActions';
import { useChat } from '@/context/ChatContext';
import { useTheme } from '@/context/ThemeContext';
import { Ionicons } from '@expo/vector-icons';
import { useEffect, useRef, useState } from 'react';
import { Animated, KeyboardAvoidingView, Platform, ScrollView, StyleSheet, Text, TextInput, TouchableOpacity, View } from 'react-native';
import Markdown from 'react-native-markdown-display';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import * as DocumentPicker from 'expo-document-picker';


function TypingDots({ color }: { color: string }) {
  const dot1 = useRef(new Animated.Value(0)).current;
  const dot2 = useRef(new Animated.Value(0)).current;
  const dot3 = useRef(new Animated.Value(0)).current;

  useEffect(() => {
    const makeAnimation = (dot: Animated.Value, delay: number) =>
      Animated.loop(
        Animated.sequence([
          Animated.delay(delay),
          Animated.timing(dot, { toValue: -6, duration: 300, useNativeDriver: true }),
          Animated.timing(dot, { toValue: 0, duration: 300, useNativeDriver: true }),
          Animated.delay(600 - delay),
        ])
      );

    const a1 = makeAnimation(dot1, 0);
    const a2 = makeAnimation(dot2, 200);
    const a3 = makeAnimation(dot3, 400);

    a1.start();
    a2.start();
    a3.start();

    return () => {
      a1.stop();
      a2.stop();
      a3.stop();
    };
  }, [dot1, dot2, dot3]);

  return (
    <View style={styles.typingDotsRow}>
      <Animated.View style={[styles.typingDot, { backgroundColor: color, transform: [{ translateY: dot1 }] }]} />
      <Animated.View style={[styles.typingDot, { backgroundColor: color, transform: [{ translateY: dot2 }] }]} />
      <Animated.View style={[styles.typingDot, { backgroundColor: color, transform: [{ translateY: dot3 }] }]} />
    </View>
  );
}

export default function Index() {
  const insets = useSafeAreaInsets();
  const { colors } = useTheme();
  const { messages, isLoading, selectedModel, sendMessage, stopGeneration, regenerateMessage, retryUserMessage, editUserMessage, token, userId } = useChat();
  const [inputText, setInputText] = useState('');
  const [hoveredId, setHoveredId] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editText, setEditText] = useState('');
  const [uploadedDocs, setUploadedDocs] = useState<{name: string; type: string}[]>([]);
  const scrollViewRef = useRef<ScrollView>(null);

  const isSendingRef = useRef(false);

const handleSend = () => {
  if (!inputText.trim()) return;
  if (isSendingRef.current) return; 
  isSendingRef.current = true;
  sendMessage(inputText, uploadedDocs.length > 0 ? uploadedDocs : undefined);
  setInputText('');
  setUploadedDocs([]);
  setTimeout(() => {
    isSendingRef.current = false; 
    scrollViewRef.current?.scrollToEnd({ animated: true });
  }, 100);
};

  const handleKeyPress = (e: any) => {
    if (Platform.OS === 'web' && e.nativeEvent.key === 'Enter' && !e.nativeEvent.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleSendButtonPress = () => {
    if (isLoading) {
      stopGeneration();
    } else {
      handleSend();
    }
  };

  const startEdit = (id: string, currentText: string) => {
    setEditingId(id);
    setEditText(currentText);
  };

  const saveEdit = () => {
    if (editingId && editText.trim()) {
      editUserMessage(editingId, editText);
    }
    setEditingId(null);
    setEditText('');
  };

  const handlePickDocument = async () => {
  try {
    const result = await DocumentPicker.getDocumentAsync({
      type: ['application/pdf', 'text/plain'],
    });

    if (result.canceled) return;

    const doc = result.assets[0];
console.log('Picked document:', doc.name, doc.size);
if (!userId) {
  console.error('No user ID — user not logged in');
  return;
}

console.log('Uploading with user_id:', userId);

const formData = new FormData();
formData.append('user_id', String(userId));

const fileResponse = await fetch(doc.uri);
const blob = await fileResponse.blob();
formData.append('file', blob, doc.name);

try {
  const uploadResponse = await fetch(`${process.env.EXPO_PUBLIC_API_BASE_URL || 'http://localhost:8000'}/documents/upload`, {
    method: 'POST',
    body: formData,
    headers: {
      'Authorization': `Bearer ${token}`,
    },
  });


  if (uploadResponse.ok) {
    console.log('Document uploaded successfully');
    const fileExt = doc.name.split('.').pop()?.toUpperCase() || 'FILE';
    setUploadedDocs(prev => [...prev, { name: doc.name, type: fileExt }]);
  } else {
    console.error('Upload failed:', uploadResponse.status);
  }
} catch (uploadError) {
  console.error('Upload error:', uploadError);
}
  } catch (error) {
    console.error('Error picking document:', error);
  }
};

  const cancelEdit = () => {
    setEditingId(null);
    setEditText('');
};

  return (
    <KeyboardAvoidingView
      style={[styles.container, { backgroundColor: colors.background }]}
      behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
      keyboardVerticalOffset={48}
    >
      <ConnectionModal />

      {messages.length === 0 ? (
        <View style={styles.centerContent}>
          <View style={[styles.iconCircle, { backgroundColor: colors.surfaceRaised }]}>
            <Ionicons name="leaf-outline" size={32} color={colors.brand} />
          </View>
          <Text style={[styles.title, { color: colors.textPrimary }]}>Your extension agent, always ready!</Text>
          <Text style={[styles.subtitle, { color: colors.textSecondary }]}>Ask me anything</Text>

          <View style={styles.chipsContainer}>
            <TouchableOpacity style={[styles.chip, { borderColor: colors.borderStrong }]}>
              <Text style={[styles.chipText, { color: colors.textPrimary }]}>Recent chats</Text>
            </TouchableOpacity>
            <TouchableOpacity style={[styles.chip, { borderColor: colors.borderStrong }]}>
              <Text style={[styles.chipText, { color: colors.textPrimary }]}>Summarize</Text>
            </TouchableOpacity>
            <TouchableOpacity style={[styles.chip, { borderColor: colors.borderStrong }]}>
              <Text style={[styles.chipText, { color: colors.textPrimary }]}>Generate report</Text>
            </TouchableOpacity>
          </View>
        </View>
      ) : (
        <ScrollView
          ref={scrollViewRef}
          style={styles.messagesContainer}
          contentContainerStyle={styles.messagesContent}
          onContentSizeChange={() => scrollViewRef.current?.scrollToEnd({ animated: true })}
        >
          <View style={styles.messagesInner}>
            {messages.map((msg) => (
              <View
                key={msg.id}
                style={[
                  styles.messageWrapper,
                  msg.type === 'user' ? styles.userMessageWrapper : styles.botMessageWrapper,
                ]}
                {...(Platform.OS === 'web' && msg.type === 'user'
                  ? {
                      onMouseEnter: () => setHoveredId(msg.id),
                      onMouseLeave: () => setHoveredId(null),
                    }
                  : {})}
              >
                {editingId === msg.id ? (
                  <View style={[styles.editBox, { backgroundColor: colors.surface }]}>
                    <TextInput
                      style={[styles.editInput, { color: colors.textPrimary, borderColor: colors.borderStrong }]}
                      value={editText}
                      onChangeText={setEditText}
                      multiline
                      autoFocus
                    />
                    <View style={styles.editButtonsRow}>
                      <TouchableOpacity style={[styles.editCancelButton, { borderColor: colors.borderStrong }]} onPress={cancelEdit}>
                        <Text style={[styles.editCancelText, { color: colors.textPrimary }]}>Cancel</Text>
                      </TouchableOpacity>
                      <TouchableOpacity
                        style={[
                          styles.editSaveButton,
                          { backgroundColor: colors.brand },
                          !editText.trim() && { backgroundColor: colors.disabled },
                        ]}
                        onPress={saveEdit}
                        disabled={!editText.trim()}
                      >
                        <Text style={[styles.editSaveText, { color: colors.onBrand }]}>Save</Text>
                      </TouchableOpacity>
                    </View>
                  </View>
                ) : msg.type === 'user' ? (
                  <View style={{ alignItems: 'flex-end' }}>
                    {msg.attachedDocs && msg.attachedDocs.length > 0 && (
                      <View style={styles.messageDocsContainer}>
                        {msg.attachedDocs.map((doc, i) => (
                          <View key={i} style={[styles.messageDocCard, { backgroundColor: colors.surfaceRaised }]}>
                            <Ionicons name="document-text" size={20} color={colors.brand} />
                            <View style={styles.messageDocInfo}>
                              <Text style={[styles.messageDocName, { color: colors.textPrimary }]} numberOfLines={1}>
                                {doc.name}
                              </Text>
                              <Text style={[styles.messageDocType, { color: colors.textSecondary }]}>
                                {doc.type}
                              </Text>
                            </View>
                          </View>
                        ))}
                      </View>
                    )}
                  <View style={[styles.messageBubble, { backgroundColor: colors.brand }]}>
                    <Text style={[styles.messageText, { color: colors.onBrand }]}>{msg.text}</Text>
                  </View>
                </View>
               ) : (
                  <View style={styles.botMessageContent}>
                    <Markdown
                      style={{
                        body: { color: colors.textPrimary, fontSize: 14, lineHeight: 20 },
                        strong: { fontWeight: '700', color: colors.textPrimary },
                        bullet_list: { marginVertical: 4 },
                        ordered_list: { marginVertical: 4 },
                        list_item: { marginVertical: 2 },
                        code_inline: { backgroundColor: colors.surfaceRaised, color: colors.textPrimary, paddingHorizontal: 4, borderRadius: 4 },
                        code_block: { backgroundColor: colors.surfaceRaised, color: colors.textPrimary, padding: 10, borderRadius: 8 },
                        heading1: { color: colors.textPrimary, fontSize: 20, fontWeight: '700' },
                        heading2: { color: colors.textPrimary, fontSize: 18, fontWeight: '700' },
                        heading3: { color: colors.textPrimary, fontSize: 16, fontWeight: '700' },
                        link: { color: colors.brand },
                      }}
                    >
                      {msg.text}
                    </Markdown>
                  </View>
                )}

                {msg.type === 'bot' && editingId !== msg.id && (
                  <MessageActions
                    messageText={msg.text}
                    onRegenerate={() => regenerateMessage(msg.id)}
                  />
                )}

                {msg.type === 'user' &&
                  editingId !== msg.id &&
                  (Platform.OS !== 'web' || hoveredId === msg.id) && (
                    <UserMessageActions
                      messageText={msg.text}
                      onRetry={() => retryUserMessage(msg.id)}
                      onEdit={() => startEdit(msg.id, msg.text)}
                    />
                  )}
              </View>
            ))}
            {isLoading && (
              <View style={styles.thinkingWrapper}>
                <TypingDots color={colors.textSecondary} />
              </View>
            )}
          </View>
        </ScrollView>
      )}

      <View
        style={[
          styles.bottomBar,
          { backgroundColor: colors.surface, borderColor: colors.border },
          Platform.OS === 'web'
            ? { marginBottom: 20, maxWidth: 680, width: '100%', alignSelf: 'center' }
            : { marginBottom: Math.max(insets.bottom, 20), marginHorizontal: 16 },
        ]}
      >
        {uploadedDocs.length > 0 && (
  <View style={styles.docChipsContainer}>
    {uploadedDocs.map((doc, i) => (
      <View key={i} style={[styles.docChip, { backgroundColor: colors.surfaceRaised }]}>
        <Text style={[styles.docChipName, { color: colors.textPrimary }]} numberOfLines={1}>
          {doc.name}
        </Text>
        <Text style={[styles.docChipType, { color: colors.textSecondary }]}>{doc.type}</Text>
        <TouchableOpacity
          onPress={() => setUploadedDocs(prev => prev.filter((_, idx) => idx !== i))}
          style={styles.docChipRemove}
        >
          <Ionicons name="close" size={14} color={colors.textSecondary} />
        </TouchableOpacity>
      </View>
    ))}
  </View>
)}
        <TextInput
          style={[styles.input, { color: colors.textPrimary }]}
          placeholder="Write a message..."
          placeholderTextColor={colors.placeholder}
          value={inputText}
          onChangeText={setInputText}
          onKeyPress={handleKeyPress}
          multiline
          editable={!isLoading}
        />
        <View style={styles.bottomActions}>
          <TouchableOpacity style={styles.iconButton} onPress={handlePickDocument}>
            <Ionicons name="add" size={22} color={colors.textPrimary} />
          </TouchableOpacity>
          <TouchableOpacity style={styles.modelSelector}>
            <Text style={[styles.modelText, { color: colors.textSecondary }]}>{selectedModel || 'Select a model'}</Text>
            <Ionicons name="chevron-down" size={14} color={colors.textSecondary} />
          </TouchableOpacity>
          <TouchableOpacity
            style={[
              styles.sendButton,
              { backgroundColor: colors.brand },
              !isLoading && !inputText.trim() && { backgroundColor: colors.disabled },
            ]}
            onPress={handleSendButtonPress}
            disabled={!isLoading && !inputText.trim()}
          >
            {isLoading ? (
              <View style={[styles.stopIcon, { backgroundColor: colors.onBrand }]} />
            ) : (
              <Ionicons name="arrow-up" size={18} color={colors.onBrand} />
            )}
          </TouchableOpacity>
        </View>
      </View>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    justifyContent: 'space-between',
  },
  centerContent: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 24,
  },
  iconCircle: {
    width: 64,
    height: 64,
    borderRadius: 32,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 16,
  },
  title: {
    fontSize: 20,
    fontWeight: 'bold',
    textAlign: 'center',
    marginBottom: 8,
  },
  subtitle: {
    fontSize: 14,
    marginBottom: 24,
  },
  chipsContainer: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    justifyContent: 'center',
    gap: 8,
  },
  chip: {
    borderWidth: 1,
    borderRadius: 20,
    paddingHorizontal: 16,
    paddingVertical: 8,
  },
  chipText: {
    fontSize: 13,
  },
  messagesContainer: {
    flex: 1,
  },
  messagesContent: {
    paddingHorizontal: 16,
    paddingVertical: 12,
    alignItems: 'center',
  },
  messagesInner: {
    width: '100%',
    maxWidth: 680,
  },
  messageWrapper: {
    marginBottom: 12,
    alignItems: 'flex-start',
  },
  userMessageWrapper: {
    alignItems: 'flex-end',
    position: 'relative',
    paddingBottom: 28,
  },
  botMessageWrapper: {
    alignItems: 'flex-start',
  },
  messageBubble: {
    maxWidth: '80%',
    paddingHorizontal: 12,
    paddingVertical: 8,
    borderRadius: 12,
  },
  botMessageContent: {
    maxWidth: '100%',
    paddingVertical: 4,
  },
  messageText: {
    fontSize: 14,
    lineHeight: 20,
  },
  thinkingWrapper: {
    paddingHorizontal: 4,
    paddingVertical: 8,
  },
  typingDotsRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
  },
  typingDot: {
    width: 7,
    height: 7,
    borderRadius: 3.5,
  },
  editBox: {
    width: '100%',
    borderRadius: 12,
    padding: 12,
  },
  editInput: {
    fontSize: 14,
    minHeight: 60,
    borderWidth: 1,
    borderRadius: 8,
    padding: 10,
    outlineStyle: 'none',
  } as any,
  editButtonsRow: {
    flexDirection: 'row',
    justifyContent: 'flex-end',
    gap: 8,
    marginTop: 10,
  },
  editCancelButton: {
    paddingHorizontal: 14,
    paddingVertical: 8,
    borderRadius: 8,
    borderWidth: 1,
  },
  editCancelText: {
    fontSize: 13,
  },
  editSaveButton: {
    paddingHorizontal: 14,
    paddingVertical: 8,
    borderRadius: 8,
  },
  editSaveText: {
    fontSize: 13,
    fontWeight: '600',
  },
  bottomBar: {
    borderRadius: 20,
    padding: 14,
    borderWidth: 1,
  },
  input: {
    fontSize: 15,
    paddingVertical: 4,
    minHeight: 24,
    outlineStyle: 'none',
  } as any,
  bottomActions: {
    flexDirection: 'row',
    alignItems: 'center',
    marginTop: 10,
  },
  iconButton: {
    marginRight: 8,
  },
  modelSelector: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    marginRight: 8,
    flex: 1,
  },
  modelText: {
    fontSize: 13,
  },
  sendButton: {
    width: 32,
    height: 32,
    borderRadius: 16,
    alignItems: 'center',
    justifyContent: 'center',
  },
  sendButtonDisabled: {
    backgroundColor: '#555',
  },
  stopIcon: {
    width: 12,
    height: 12,
    borderRadius: 2,
  },
  docChipsContainer: {
  flexDirection: 'row',
  flexWrap: 'wrap',
  gap: 8,
  marginBottom: 10,
},
docChip: {
  flexDirection: 'row',
  alignItems: 'center',
  paddingHorizontal: 10,
  paddingVertical: 6,
  borderRadius: 12,
  gap: 6,
  maxWidth: 200,
},
docChipName: {
  fontSize: 12,
  fontWeight: '500',
  maxWidth: 130,
},
docChipType: {
  fontSize: 10,
  fontWeight: '600',
},
docChipRemove: {
  padding: 2,
},
messageDocsContainer: {
  flexDirection: 'column',
  gap: 6,
  marginBottom: 6,
  alignItems: 'flex-end',
},
messageDocCard: {
  flexDirection: 'row',
  alignItems: 'center',
  paddingHorizontal: 12,
  paddingVertical: 10,
  borderRadius: 12,
  gap: 10,
  maxWidth: 280,
},
messageDocInfo: {
  flex: 1,
},
messageDocName: {
  fontSize: 13,
  fontWeight: '600',
},
messageDocType: {
  fontSize: 11,
  marginTop: 2,
},
});