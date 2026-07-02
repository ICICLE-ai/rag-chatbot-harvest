import { useEffect, useState } from 'react';

const API_BASE_URL = process.env.EXPO_PUBLIC_API_BASE_URL || 'http://localhost:8000';

export function useAuth() {
  const [userId, setUserId] = useState<number | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [authError, setAuthError] = useState(false);

  useEffect(() => {
    const fetchAuth = async () => {
      try {
        const storedToken = localStorage.getItem('access_token');
        const storedUserId = localStorage.getItem('user_id');

        if (storedToken && storedUserId) {
          setToken(storedToken);
          setUserId(parseInt(storedUserId));
          setAuthLoading(false);
          return;
        }

        const meResponse = await fetch(`${API_BASE_URL}/auth/me`, {
          credentials: 'include',
        });
        if (meResponse.ok) {
          const meData = await meResponse.json();
          setUserId(meData.user_id);

          const tokenResponse = await fetch(`${API_BASE_URL}/auth/token`, {
            credentials: 'include',
          });
          if (tokenResponse.ok) {
            const data = await tokenResponse.json();
            setToken(data.token);
          }
        } else {
          setAuthError(true);
        }
      } catch (error) {
        console.error('Auth check failed:', error);
        setAuthError(true);
      } finally {
        setAuthLoading(false);
      }
    };

    fetchAuth();
  }, []);

  return { userId, token, authLoading, authError };
}