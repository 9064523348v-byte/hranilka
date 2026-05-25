import React from "react";
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

import { apiRequest, clearStoredToken, getStoredToken, setStoredToken } from "../api/client.js";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => getStoredToken());
  const [user, setUser] = useState(null);
  const [isLoading, setIsLoading] = useState(Boolean(token));

  const logout = useCallback(() => {
    clearStoredToken();
    setToken(null);
    setUser(null);
  }, []);

  const loadCurrentUser = useCallback(async () => {
    if (!getStoredToken()) {
      setIsLoading(false);
      return;
    }

    try {
      const currentUser = await apiRequest("/api/auth/me");
      setUser(currentUser);
    } catch {
      logout();
    } finally {
      setIsLoading(false);
    }
  }, [logout]);

  useEffect(() => {
    loadCurrentUser();
  }, [loadCurrentUser, token]);

  const login = useCallback(async ({ username, password }) => {
    const response = await apiRequest("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });

    setStoredToken(response.access_token);
    setToken(response.access_token);
    const currentUser = await apiRequest("/api/auth/me");
    setUser(currentUser);
  }, []);

  const value = useMemo(
    () => ({
      isAuthenticated: Boolean(token),
      isLoading,
      login,
      logout,
      token,
      user,
    }),
    [isLoading, login, logout, token, user],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used inside AuthProvider");
  }

  return context;
}
