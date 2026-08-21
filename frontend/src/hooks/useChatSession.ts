import { useState, useRef } from 'react';
import { Message } from '../context/ChatContext';

// const API_BASE_URL = 'http://localhost:8000';

const API_BASE_URL =
  process.env.EXPO_PUBLIC_API_BASE_URL || 'http://localhost:8000';

export function useChatSession(userId: number | null, selectedModel: string) {
  const [chatId, setChatIdState] = useState<number | null>(null);
  const chatIdRef = useRef<number | null>(null);

  const setChatId = (id: number | null) => {
    chatIdRef.current = id;
    setChatIdState(id);
  };

  const createChatIfNeeded = async (): Promise<number | null> => {
    if (chatIdRef.current) return chatIdRef.current;
    if (!userId) return null;

    try {
      const response = await fetch(`${API_BASE_URL}/chats`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'include',
        body: JSON.stringify({
          user_id: userId,
          selected_model: selectedModel,
          title: 'New Chat',
        }),
      });
      if (response.ok) {
        const data = await response.json();
        console.log('[CHAT SESSION] Created new chat:', data.id);
        setChatId(data.id);
        return data.id;
      }
    } catch (error) {
      console.error('Failed to create chat session:', error);
    }
    return null;
  };

  const loadMessageHistory = async (id: number): Promise<Message[]> => {
    try {
      const response = await fetch(`${API_BASE_URL}/chats/${id}/messages?limit=50`, {
        credentials: 'include',
      });
      if (response.ok) {
        const data = await response.json();
        return data.map((m: any) => ({
          id: m.id.toString(),
          type: m.role === 'user' ? 'user' : 'bot',
          text: m.content,
          timestamp: new Date(m.created_at).getTime(),
        }));
      }
    } catch (error) {
      console.error('Failed to load message history:', error);
    }
    return [];
  };

  const loadUserChats = async (uid: number) => {
    try {
      const response = await fetch(`${API_BASE_URL}/users/${uid}/chats`, {
        credentials: 'include',
      });
      if (response.ok) {
        return await response.json();
      }
    } catch (error) {
      console.error('Failed to load user chats:', error);
    }
    return [];
  };

  const resetChat = () => {
    console.log('[CHAT SESSION] Resetting chat');
    setChatId(null);
  };

  return { chatId, setChatId, createChatIfNeeded, loadMessageHistory, loadUserChats, resetChat };
}