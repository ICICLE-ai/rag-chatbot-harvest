import { useEffect, useRef, useState } from 'react';

const WS_BASE_URL = process.env.EXPO_PUBLIC_WS_BASE_URL || 'ws://localhost:8001/ws/chat';
const MAX_RECONNECT_ATTEMPTS = 5;
const RECONNECT_DELAYS = [1000, 2000, 4000, 8000, 16000];
const REQUEST_TIMEOUT_MS = 5 * 60 * 1000; // 5 minutes

export type ConnectionStatus = 'connecting' | 'connected' | 'disconnected' | 'reconnecting' | 'error';

export function useWebSocket(
  token: string | null,
  chatId: number | null,
  selectedModel: string,
  onMessage: (text: string, title?: string) => void
) {
  const [connectionStatus, setConnectionStatus] = useState<ConnectionStatus>('connecting');
  const [reconnectAttempt, setReconnectAttempt] = useState(0);
  const [verified, setVerified] = useState(false);

  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const intentionalCloseRef = useRef(false);

  const chatIdRef = useRef<number | null>(chatId);
  const selectedModelRef = useRef<string>(selectedModel);

  const pendingRequestsRef = useRef<Map<string, ReturnType<typeof setTimeout>>>(new Map());
  const timedOutRequestsRef = useRef<Set<string>>(new Set());

  useEffect(() => { chatIdRef.current = chatId; }, [chatId]);
  useEffect(() => { selectedModelRef.current = selectedModel; }, [selectedModel]);

  useEffect(() => {
    if (token) {
      connectWebSocket();
    }

    return () => {
      intentionalCloseRef.current = true;
      if (reconnectTimerRef.current) {
        clearTimeout(reconnectTimerRef.current);
      }
      pendingRequestsRef.current.forEach(timeout => clearTimeout(timeout));
      pendingRequestsRef.current.clear();
      timedOutRequestsRef.current.clear();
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
      console.log('[WS] Connected');
      setConnectionStatus('connected');
      setReconnectAttempt(0);
      setVerified(true);
    };

    ws.onmessage = (event) => {
      const raw: string = event.data;
      console.log('[RAW MESSAGE]', raw);

      if (typeof raw !== 'string') {
        console.warn('[WS] Non-string message received, ignoring.');
        return;
      }

      let data: any;
      try {
        data = JSON.parse(raw);
      } catch {
        console.log('[PLAIN TEXT]', raw);
        onMessage(raw);
        return;
      }

      console.log('[PARSED MESSAGE]', data);

      if (data.request_id && timedOutRequestsRef.current.has(data.request_id)) {
        console.log(`[IGNORED] Response for timed-out request_id: ${data.request_id}`);
        timedOutRequestsRef.current.delete(data.request_id);
        return;
      }

      if (data.request_id) {
        const timeout = pendingRequestsRef.current.get(data.request_id);
        if (timeout) {
          clearTimeout(timeout);
          pendingRequestsRef.current.delete(data.request_id);
          console.log(`[TIMEOUT CLEARED] request_id: ${data.request_id}`);
        }
      }

      if (data.type === 'bot_response') {
        if (data.status === 'failed') {
          onMessage(data.message || 'Something went wrong. Please try again.');
        } else {
          onMessage(data.message, data.title ?? undefined);
        }
      } else if (data.type === 'error') {
        const errorMessages: Record<string, string> = {
          AUTH_REQUIRED: 'Please log in to continue.',
          AUTH_INVALID: 'Your session has expired. Please log in again.',
          INVALID_USERNAME: 'Unable to verify your account. Please log in again.',
          API_SERVICE_UNAVAILABLE: 'The chat service is temporarily unavailable. Please try again.',
          MODEL_SERVICE_UNAVAILABLE: 'The selected model is temporarily unavailable. Please try again.',
          GENERATION_FAILED: 'The model could not generate a response. Please try again.',
          ASSISTANT_SAVE_FAILED: 'A response was generated but could not be saved. Please try again.',
          EMPTY_MESSAGE: 'Please enter a message.',
        };
        const friendlyMessage = errorMessages[data.error_code] || 'Something went wrong. Please try again.';
        onMessage(friendlyMessage);
      } else if (
        data.type === 'server_ack' ||
        data.message === 'Message received.' ||
        data.state
      ) {
        console.log('[ACK/STATE]', data);
      } else {
        console.log('[UNKNOWN]', data);
        onMessage(JSON.stringify(data));
      }
    };

    ws.onerror = () => {
      console.error('[WS ERROR]');
      setConnectionStatus('error');
    };

    ws.onclose = () => {
      console.log('[WS] Disconnected');
      wsRef.current = null;

      if (intentionalCloseRef.current) return;

      if (attempt >= MAX_RECONNECT_ATTEMPTS) {
        setConnectionStatus('disconnected');
        onMessage('Unable to connect to the server. Please refresh the page and try again.');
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

  const sendToServer = (message: string) => {
    if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) {
      console.error('[WS] WebSocket not open');
      return false;
    }

    const request_id = `${Date.now()}-${Math.random().toString(36).slice(2)}`;

    const payload = {
      message,
      model_key: selectedModelRef.current,
      request_id,
      chat_id: chatIdRef.current,
    };

    const timeoutId = setTimeout(() => {
      console.log(`[REQUEST TIMEOUT] request_id: ${request_id} exceeded ${REQUEST_TIMEOUT_MS}ms`);
      onMessage('Request took too long to complete. Please try again.');
      timedOutRequestsRef.current.add(request_id);
      pendingRequestsRef.current.delete(request_id);
    }, REQUEST_TIMEOUT_MS);

    pendingRequestsRef.current.set(request_id, timeoutId);
    console.log(`[SEND] request_id: ${request_id}`, payload);
    wsRef.current.send(JSON.stringify(payload));
    return true;
  };

  return { connectionStatus, reconnectAttempt, verified, reconnect, sendToServer };
}