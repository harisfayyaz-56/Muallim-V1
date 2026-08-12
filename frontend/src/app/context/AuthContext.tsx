import React, { createContext, useState, useContext, useEffect } from 'react';
import * as authAPI from '../../api/auth';
import { getProfile } from '../../api/profile';

interface AuthContextType {
  accessToken: string | null;
  refreshToken: string | null;
  isAuthenticated: boolean;
  user: any | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<any>;
  googleLogin: (idToken: string) => Promise<any>;
  logout: () => Promise<void>;
  setTokens: (access: string, refresh: string) => void;
  clearTokens: () => void;
  fetchUserProfile: (token: string) => Promise<any>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

const STORAGE_KEY_ACCESS = 'muallim_access_token';
const STORAGE_KEY_REFRESH = 'muallim_refresh_token';

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [accessToken, setAccessToken] = useState<string | null>(() => localStorage.getItem(STORAGE_KEY_ACCESS));
  const [refreshToken, setRefreshToken] = useState<string | null>(() => localStorage.getItem(STORAGE_KEY_REFRESH));
  const [user, setUser] = useState<any | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  const setTokens = (access: string, refresh: string) => {
    setAccessToken(access);
    setRefreshToken(refresh);
    localStorage.setItem(STORAGE_KEY_ACCESS, access);
    localStorage.setItem(STORAGE_KEY_REFRESH, refresh);
  };

  const clearTokens = () => {
    setAccessToken(null);
    setRefreshToken(null);
    setUser(null);
    localStorage.removeItem(STORAGE_KEY_ACCESS);
    localStorage.removeItem(STORAGE_KEY_REFRESH);
  };

  const fetchUserProfile = async (token: string) => {
    try {
      const userProfile = await getProfile(token);
      setUser(userProfile);
      return userProfile;
    } catch (error) {
      console.error('Error fetching profile:', error);
      clearTokens();
      return null;
    }
  };

  // Load user profile on mount if token exists
  useEffect(() => {
    const stored_access = localStorage.getItem(STORAGE_KEY_ACCESS);
    if (stored_access) {
      (async () => {
        setLoading(true);
        await fetchUserProfile(stored_access);
        setLoading(false);
      })();
    } else {
      setLoading(false);
    }
  }, []);

  const login = async (email: string, password: string) => {
    const response = await authAPI.login({ email, password });
    setTokens(response.access, response.refresh);
    const profile = await fetchUserProfile(response.access);
    return profile;
  };

  const googleLogin = async (idToken: string) => {
    const { DEFAULT_TIMEZONE } = await import('../../utils/preferences');
    const response = await authAPI.googleAuth(idToken, DEFAULT_TIMEZONE);
    setTokens(response.access, response.refresh);
    const profile = await fetchUserProfile(response.access);
    return profile;
  };

  const logout = async () => {
    sessionStorage.setItem('muallim_logging_out', 'true');
    if (refreshToken) {
      try {
        await authAPI.logout(refreshToken);
      } catch (error) {
        console.error('Logout error:', error);
      }
    }
    clearTokens();
    window.location.href = '/login';
  };

  return (
    <AuthContext.Provider
      value={{
        accessToken,
        refreshToken,
        isAuthenticated: !!accessToken,
        user,
        loading,
        login,
        googleLogin,
        logout,
        setTokens,
        clearTokens,
        fetchUserProfile,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used inside AuthProvider');
  }
  return context;
}
