import { createContext, ReactNode, useCallback, useContext, useEffect, useState } from "react";
import { api, Me } from "../api";

interface AuthState {
  user: Me | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  devLogin: (role: Me["role"]) => Promise<void>;
  register: (email: string, password: string, nickname: string) => Promise<void>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
}

const Ctx = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Me | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    try {
      setUser(await api.me());
    } catch {
      // 로그인하지 않았을 때(401)는 정상 상태다
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const login = async (email: string, password: string) => {
    setUser(await api.login(email, password));
  };
  const devLogin = async (role: Me["role"]) => {
    setUser(await api.devLogin(role));
  };
  const register = async (email: string, password: string, nickname: string) => {
    setUser(await api.register(email, password, nickname));
  };
  const logout = async () => {
    await api.logout();
    setUser(null);
  };

  return (
    <Ctx.Provider value={{ user, loading, login, devLogin, register, logout, refresh }}>{children}</Ctx.Provider>
  );
}

export function useAuth(): AuthState {
  const v = useContext(Ctx);
  if (!v) throw new Error("AuthProvider가 필요합니다.");
  return v;
}

const RANK = { user: 1, team: 2, fde: 3, admin: 4 } as const;
export function hasRole(user: Me | null, min: keyof typeof RANK): boolean {
  return !!user && RANK[user.role] >= RANK[min];
}
