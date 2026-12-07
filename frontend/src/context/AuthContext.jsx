import { createContext, useContext, useEffect, useState } from 'react';
import api from '../api/client';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem('smart_academic_token'));
  const [user, setUser] = useState(() => {
    const raw = localStorage.getItem('smart_academic_user');
    try {
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  });
  const [securityNotice, setSecurityNotice] = useState(null);
  const [loading, setLoading] = useState(Boolean(token));

  const refreshMe = async () => {
    if (!localStorage.getItem('smart_academic_token')) {
      setLoading(false);
      return;
    }
    try {
      const { data } = await api.get('/auth/me');
      setUser(data);
      localStorage.setItem('smart_academic_user', JSON.stringify(data));
    } catch {
      localStorage.removeItem('smart_academic_token');
      localStorage.removeItem('smart_academic_user');
      setToken(null);
      setUser(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    refreshMe();
  }, []);

  const login = async (credentials) => {
    const { data } = await api.post('/auth/login', credentials);
    localStorage.setItem('smart_academic_token', data.access_token);
    localStorage.setItem('smart_academic_user', JSON.stringify(data.user));
    setToken(data.access_token);
    setUser(data.user);
    setSecurityNotice(data.security_notice || null);
    return data;
  };

  const logout = async () => {
    try {
      await api.post('/auth/logout');
    } catch {
      // Ignore logout network error
    }
    localStorage.removeItem('smart_academic_token');
    localStorage.removeItem('smart_academic_user');
    setToken(null);
    setUser(null);
    setSecurityNotice(null);
  };

  return (
    <AuthContext.Provider
      value={{
        token,
        user,
        loading,
        securityNotice,
        clearSecurityNotice: () => setSecurityNotice(null),
        login,
        logout,
        refreshMe,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
