import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { api, unwrap } from "../api/client";
import type { LoginResponse, User } from "../api/types";
import { clearToken, getToken, setToken, UNAUTHORIZED_EVENT } from "./token";

type AuthValue = {
  token: string | null;
  user: User | undefined;
  login: (email: string, password: string) => Promise<void>;
  register: (fullName: string, email: string, password: string) => Promise<void>;
  logout: () => void;
};

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [token, setTokenState] = useState<string | null>(getToken());

  const logout = useCallback(() => {
    clearToken();
    setTokenState(null);
    queryClient.clear();
  }, [queryClient]);

  // the api client fires this when the server says the token is no longer valid
  useEffect(() => {
    window.addEventListener(UNAUTHORIZED_EVENT, logout);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, logout);
  }, [logout]);

  const { data: user } = useQuery({
    queryKey: ["me"],
    queryFn: () => unwrap(api.GET("/api/v1/users/me")),
    enabled: token !== null,
  });

  const login = useCallback(async (email: string, password: string) => {
    const data = (await unwrap(
      api.POST("/api/v1/users/login", { body: { email, password } }),
    )) as LoginResponse;

    setToken(data.access_token);
    setTokenState(data.access_token);
  }, []);

  const register = useCallback(
    async (fullName: string, email: string, password: string) => {
      await unwrap(
        api.POST("/api/v1/users/register", {
          body: { full_name: fullName, email, password },
        }),
      );
      await login(email, password);
    },
    [login],
  );

  const value = useMemo(
    () => ({ token, user, login, register, logout }),
    [token, user, login, register, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const value = useContext(AuthContext);

  if (!value) {
    throw new Error("useAuth must be used inside AuthProvider");
  }

  return value;
}
