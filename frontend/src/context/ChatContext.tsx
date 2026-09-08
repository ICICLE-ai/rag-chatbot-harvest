import { createContext, ReactNode, useContext, useEffect, useRef, useState } from 'react';
import { useAuth } from '../hooks/useAuth';
import { useChatSession } from '../hooks/useChatSession';
import { useWebSocket, ConnectionStatus } from '../hooks/useWebSocket';

export type Message = {
  id: string;
  type: 'user' | 'bot';
  text: string;
  timestamp: number;
  attachedDocs?: {name: string; type: string}[];
};

export type ChatListItem = {
  id: number;
  title: string;
};

type ChatContextType = {
  messages: Message[];
  isLoading: boolean;
  selectedModel: string;
  token: string | null;
  setSelectedModel: (model: string) => void;
  sendMessage: (text: string, attachedDocs?: {name: string; type: string}[]) => void;
  stopGeneration: () => void;
  startNewChat: () => void;
  regenerateMessage: (messageId: string) => void;
  retryUserMessage: (messageId: string) => void;
  editUserMessage: (messageId: string, newText: string) => void;
  connectionStatus: ConnectionStatus;
  reconnectAttempt: number;
  reconnect: () => void;
  verified: boolean;
  userId: number | null;
  chatId: number | null;
  chatList: ChatListItem[];
  refreshChatList: () => void;
  switchToChat: (id: number) => void;
};

const ChatContext = createContext<ChatContextType | undefined>(undefined);

export function ChatProvider({ children }: { children: ReactNode }) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [selectedModel, setSelectedModel] = useState('');
  const [chatList, setChatList] = useState<ChatListItem[]>([]);
  const pendingBotMessageId = useRef<string | null>(null);
  const chatIdRef = useRef<number | null>(null);

  const API_BASE = process.env.EXPO_PUBLIC_API_BASE_URL || 'http://localhost:8000';

  // Fetch default model from backend on startup
  useEffect(() => {
    async function fetchDefaultModel() {
      try {
        const res = await fetch(`${API_BASE}/models`);
        const data = await res.json();
        if (data.default_model) {
          setSelectedModel(data.default_model);
          console.log('[MODEL] Using backend default:', data.default_model);
        }
      } catch (e) {
        console.log('[MODEL] Failed to fetch default model:', e);
      }
    }
    fetchDefaultModel();
  }, []);
  
  const { userId, token: initialToken } = useAuth();
  // Local copy of the token that can be silently updated when
  // useWebSocket refreshes it, without needing useAuth to re-fetch.
  const [currentToken, setCurrentToken] = useState<string | null>(initialToken);

  useEffect(() => {
    setCurrentToken(initialToken);
  }, [initialToken]);

  const { chatId, setChatId, createChatIfNeeded, loadMessageHistory, loadUserChats, resetChat } =
    useChatSession(userId, selectedModel);

  useEffect(() => {
    chatIdRef.current = chatId;
  }, [chatId]);

  const refreshChatList = async () => {
    if (!userId) return;
    const chats = await loadUserChats(userId);
    setChatList(chats.map((c: any) => ({ id: c.id, title: c.title })));
  };

  useEffect(() => {
    if (userId) {
      refreshChatList();
    }
  }, [userId]);

  const switchToChat = async (id: number) => {
    setChatId(id);
    const history = await loadMessageHistory(id);
    setMessages(history);
  };

  const handleIncomingMessage = (text: string, title?: string) => {
    console.log('[INCOMING MESSAGE]', text, title);
    finalizeBotMessage(text);
    if (title && chatIdRef.current) {
      setChatList((prev) =>
        prev.map((c) => (c.id === chatIdRef.current ? { ...c, title } : c))
      );
    }
  };

  const handleTokenRefreshed = (newToken: string) => {
    console.log('[TOKEN REFRESHED] Updating current token');
    setCurrentToken(newToken);
  };

  const { connectionStatus, reconnectAttempt, verified, reconnect, sendToServer } = useWebSocket(
    currentToken,
    chatId,
    selectedModel,
    handleIncomingMessage,
    handleTokenRefreshed
  );

  const finalizeBotMessage = (text: string) => {
    console.log('[FINALIZE BOT MESSAGE]', text);
    const pendingId = pendingBotMessageId.current;
    if (pendingId) {
      setMessages((prev) =>
        prev.map((m) => (m.id === pendingId ? { ...m, text } : m))
      );
    } else {
      setMessages((prev) => [
        ...prev,
        { id: Date.now().toString(), type: 'bot', text, timestamp: Date.now() },
      ]);
    }
    pendingBotMessageId.current = null;
    setIsLoading(false);
    refreshChatList();
  };

 const sendMessage = async (text: string, attachedDocs?: {name: string; type: string}[]) => {
  console.log('[sendMessage] attachedDocs:', attachedDocs);  
  if (!text.trim()) return;

    const resolvedChatId = await createChatIfNeeded();

    if (!resolvedChatId) {
      setMessages((prev) => [
        ...prev,
        {
          id: Date.now().toString(),
          type: 'bot',
          text: 'Unable to start a chat session. The server may be unavailable. Please try again.',
          timestamp: Date.now(),
        },
      ]);
      return;
    }

    const userMessage: Message = {
      id: Date.now().toString(),
      type: 'user',
      text,
      timestamp: Date.now(),
      attachedDocs,
    };

    setMessages((prev) => [...prev, userMessage]);
    await refreshChatList();

    const sent = sendToServer(text);
    if (sent) {
      setIsLoading(true);
      pendingBotMessageId.current = null;
    } else {
      setMessages((prev) => [
        ...prev,
        {
          id: (Date.now() + 1).toString(),
          type: 'bot',
          text: 'Not connected to the server. Please wait and try again.',
          timestamp: Date.now(),
        },
      ]);
    }
  };

  const regenerateMessage = (messageId: string) => {
    setMessages((prev) => {
      const index = prev.findIndex((m) => m.id === messageId);
      if (index === -1) return prev;
      const userMessage = prev[index - 1];
      if (userMessage) {
        sendToServer(userMessage.text);
        setIsLoading(true);
        pendingBotMessageId.current = messageId;
      }
      return prev;
    });
  };

  const retryUserMessage = (messageId: string) => {
    setMessages((prev) => {
      const index = prev.findIndex((m) => m.id === messageId);
      if (index === -1) return prev;
      const userMsg = prev[index];
      sendToServer(userMsg.text);
      setIsLoading(true);
      return [...prev.slice(0, index), { ...userMsg, timestamp: Date.now() }];
    });
  };

  const editUserMessage = (messageId: string, newText: string) => {
    setMessages((prev) => {
      const index = prev.findIndex((m) => m.id === messageId);
      if (index === -1) return prev;
      const editedMessage: Message = {
        ...prev[index],
        text: newText,
        timestamp: Date.now(),
      };
      const updated = [...prev.slice(0, index), editedMessage];
      sendToServer(newText);
      setIsLoading(true);
      return updated;
    });
  };

  const stopGeneration = () => {
    pendingBotMessageId.current = null;
    setIsLoading(false);
  };

  const startNewChat = async () => {
    stopGeneration();
    setMessages([]);
    await refreshChatList();
    resetChat();
  };

  return (
    <ChatContext.Provider
      value={{
        messages,
        isLoading,
        selectedModel,
        token: currentToken,
        setSelectedModel,
        sendMessage,
        stopGeneration,
        startNewChat,
        regenerateMessage,
        retryUserMessage,
        editUserMessage,
        connectionStatus,
        reconnectAttempt,
        reconnect,
        verified,
        userId,
        chatId,
        chatList,
        refreshChatList,
        switchToChat,
      }}
    >
      {children}
    </ChatContext.Provider>
  );
}

export function useChat() {
  const context = useContext(ChatContext);
  if (!context) {
    throw new Error('useChat must be used within a ChatProvider');
  }
  return context;
}