'use client';

import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { api } from '@/lib/api';
import { useRouter } from 'next/navigation';

interface AuthContextType {
  user: any;
  subscription: any;
  loading: boolean;
  login: (token?: string) => Promise<void>;
  logout: () => Promise<void>;
  reloadUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType>({} as AuthContextType);

export const AuthProvider = ({ children }: { children: React.ReactNode }) => {
  const [user, setUser] = useState<any>(null);
  const [subscription, setSubscription] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const router = useRouter();

  const hasBrowserToken = () => {
    if (typeof window === 'undefined') {
      return false;
    }
    const localToken = window.localStorage.getItem('access_token');
    const sessionToken = window.sessionStorage.getItem('access_token');
    return Boolean(localToken || sessionToken);
  };

  const loadUser = useCallback(async (): Promise<any | null> => {
    try {
      const shouldTryAuth = process.env.NODE_ENV === 'production' || hasBrowserToken();

      if (!shouldTryAuth) {
        setUser(null);
        setSubscription(null);
        return null;
      }

      const userData = await api.getMe();
      setUser(userData);

      try {
        const subData = await api.getSubscription();
        setSubscription(subData);
      } catch (subError) {
        console.warn('Subscription fetch failed, setting default free plan', subError);
        setSubscription({
          plan_name: 'free',
          status: 'free',
          is_active: true,
          role: userData?.role || 'client',
          can_use_pro_features: userData?.role === 'admin',
        });
      }

      return userData;
    } catch (error) {
      console.log('Auth error:', error);
      api.clearToken();
      setUser(null);
      setSubscription(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadUser();
  }, [loadUser]);

  const login = async (token?: string) => {
    if (token) {
      api.persistToken(token, true);
    }

    setLoading(true);
    const userData = await loadUser();

    if (!userData) {
      throw new Error('Не удалось выполнить вход');
    }

    if (typeof window !== 'undefined') {
      window.location.href = '/dashboard';
    }
  };

  const logout = async () => {
    try {
      await api.logout();
    } catch (error) {
      console.warn('Logout API failed:', error);
    } finally {
      api.clearToken();
      setUser(null);
      setSubscription(null);
      router.push('/login');
    }
  };

  return (
    <AuthContext.Provider value={{ user, subscription, loading, login, logout, reloadUser: loadUser }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => useContext(AuthContext);