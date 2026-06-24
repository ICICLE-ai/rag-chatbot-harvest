import { createContext, ReactNode, useContext, useEffect, useRef, useState } from 'react';

export type Message = {
  id: string;
  type: 'user' | 'bot';
  text: string;
  timestamp: number;
};

export type ConnectionStatus = 'connecting' | 'connected' | 'disconnected' | 'reconnecting' | 'error';

type ChatContextType = {
  messages: Message[];
  isLoading: boolean;
  selectedModel: string;
  setSelectedModel: (model: string) => void;
  sendMessage: (text: string) => void;
  stopGeneration: () => void;
  startNewChat: () => void;
  regenerateMessage: (messageId: string) => void;
  retryUserMessage: (messageId: string) => void;
  editUserMessage: (messageId: string, newText: string) => void;
  connectionStatus: ConnectionStatus;
  reconnectAttempt: number;
  reconnect: () => void;
  verified: boolean;
};

const ChatContext = createContext<ChatContextType | undefined>(undefined);

const WS_BASE_URL = 'ws://localhost:8000/ws/chat';
const MAX_RECONNECT_ATTEMPTS = 5;
const RECONNECT_DELAYS = [1000, 2000, 4000, 8000, 16000];

export function ChatProvider({ children }: { children: ReactNode }) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [selectedModel, setSelectedModel] = useState('');
  const [connectionStatus, setConnectionStatus] = useState<ConnectionStatus>('connecting');
  const [reconnectAttempt, setReconnectAttempt] = useState(0);
  const [verified, setVerified] = useState(false);
  const [token, setToken] = useState<string | null>(null);

  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const intentionalCloseRef = useRef(false);
  const pendingBotMessageId = useRef<string | null>(null);

  // Check if logged in and fetch token
  useEffect(() => {
    const fetchToken = async () => {
      try {
        const meResponse = await fetch('http://localhost:8000/auth/me', {
          credentials: 'include',
        });
        if (meResponse.ok) {
          const tokenResponse = await fetch('http://localhost:8000/auth/token', {
            credentials: 'include',
          });
          if (tokenResponse.ok) {
            const data = await tokenResponse.json();
            setToken(data.token);
          }
        } else {
          setConnectionStatus('disconnected');
        }
      } catch (error) {
        console.error('Auth check failed:', error);
        setConnectionStatus('disconnected');
      }
    };

    fetchToken();
  }, []);

  // Connect WebSocket once token is available
  useEffect(() => {
    if (token) {
      connectWebSocket();
    }

    return () => {
      intentionalCloseRef.current = true;
      if (reconnectTimerRef.current) {
        clearTimeout(reconnectTimerRef.current);
      }
      wsRef.current?.close();
    };
  }, [token]);

  const connectWebSocket = (attempt: number = 0) => {
    if (!token) {
      setConnectionStatus('disconnected');
      return;
    }

    intentionalCloseRef.current = false;
    setConnectionStatus(attempt === 0 ? 'connecting' : 'reconnecting');
    setReconnectAttempt(attempt);

    const ws = new WebSocket(`${WS_BASE_URL}?token=${token}`);

    ws.onopen = () => {
      setConnectionStatus('connected');
      setReconnectAttempt(0);
      setVerified(true);
    };

    ws.onmessage = (event) => {
      handleIncomingMessage(event.data);
    };

    ws.onerror = () => {
      setConnectionStatus('error');
    };

    ws.onclose = () => {
      wsRef.current = null;

      if (intentionalCloseRef.current) {
        return;
      }

      if (attempt >= MAX_RECONNECT_ATTEMPTS) {
        setConnectionStatus('disconnected');
        return;
      }

      setConnectionStatus('reconnecting');
      const delay = RECONNECT_DELAYS[attempt] ?? RECONNECT_DELAYS[RECONNECT_DELAYS.length - 1];

      reconnectTimerRef.current = setTimeout(() => {
        connectWebSocket(attempt + 1);
      }, delay);
    };

    wsRef.current = ws;
  };

  const reconnect = () => {
    if (reconnectTimerRef.current) {
      clearTimeout(reconnectTimerRef.current);
    }
    setVerified(false);
    intentionalCloseRef.current = true;
    wsRef.current?.close();
    intentionalCloseRef.current = false;
    connectWebSocket(0);
  };

  const handleIncomingMessage = (raw: string) => {
    let data: any;
    try {
      data = JSON.parse(raw);
    } catch {
      finalizeBotMessage('Received an unreadable response from the server.');
      return;
    }

    if (data.type === 'bot_response' && data.status === 'success') {
      finalizeBotMessage(data.message);
    } else if (data.type === 'bot_response' && data.status === 'failed') {
      finalizeBotMessage(data.message || 'Something went wrong. Please try again.');
    } else if (data.type === 'error') {
      finalizeBotMessage(data.message || 'Something went wrong. Please try again.');
    } else {
      finalizeBotMessage('Received an unexpected response from the server.');
    }
  };

  const finalizeBotMessage = (text: string) => {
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
  };

  const sendToServer = (historyToSend: Message[]) => {
    if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) {
      setMessages((prev) => [
        ...prev,
        { id: (Date.now() + 1).toString(), type: 'bot', text: 'Not connected to the server. Please wait and try again.', timestamp: Date.now() },
      ]);
      setIsLoading(false);
      return;
    }

    const payload = {
      messages: historyToSend.map((m) => ({ role: m.type === 'user' ? 'user' : 'assistant', content: m.text })),
    };

    setIsLoading(true);
    pendingBotMessageId.current = null;

    wsRef.current.send(JSON.stringify(payload));
  };

  const sendMessage = (text: string) => {
    if (!text.trim()) return;

    const userMessage: Message = {
      id: Date.now().toString(),
      type: 'user',
      text,
      timestamp: Date.now(),
    };

    setMessages((prev) => {
      const updated = [...prev, userMessage];
      sendToServer(updated);
      return updated;
    });
  };

  const regenerateMessage = (messageId: string) => {
    setMessages((prev) => {
      const index = prev.findIndex((m) => m.id === messageId);
      if (index === -1) return prev;

      const historyUpToUser = prev.slice(0, index);
      sendToServer(historyUpToUser);
      pendingBotMessageId.current = messageId;

      return prev;
    });
  };

  const retryUserMessage = (messageId: string) => {
    setMessages((prev) => {
      const index = prev.findIndex((m) => m.id === messageId);
      if (index === -1) return prev;

      const userMsg = prev[index];
      const historyToSend = prev.slice(0, index + 1);

      sendToServer(historyToSend);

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

      sendToServer(updated);

      return updated;
    });
  };

  const stopGeneration = () => {
    pendingBotMessageId.current = null;
    setIsLoading(false);
  };

  const startNewChat = () => {
    stopGeneration();
    setMessages([]);
  };

  return (
    <ChatContext.Provider
      value={{
        messages,
        isLoading,
        selectedModel,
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