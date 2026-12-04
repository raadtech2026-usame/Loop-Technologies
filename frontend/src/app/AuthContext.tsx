import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import {
  apiRequest,
  clearStoredTokens,
  getStoredTokens,
  setActiveOrganizationId,
  setStoredTokens,
} from '@/services/apiClient';
import type { AuthTokenResponse, MeResponse } from '@/types/api';

interface AuthContextValue {
  me: MeResponse | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  hasPermission: (perm: string) => boolean;
  applyAuthTokens: (auth: AuthTokenResponse) => Promise<void>;
  switchOrganization: (orgId: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshProfile: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [me, setMe] = useState<MeResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const refreshProfile = useCallback(async () => {
    const { accessToken } = getStoredTokens();
    if (!accessToken) {
      setMe(null);
      setIsLoading(false);
      return;
    }
    try {
      const profile = await apiRequest<MeResponse>('/auth/me');
      setMe(profile);
    } catch {
      clearStoredTokens();
      setMe(null);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshProfile();
  }, [refreshProfile]);

  const applyAuthTokens = useCallback(
    async (auth: AuthTokenResponse) => {
      setStoredTokens(auth.access_token, auth.refresh_token, auth.active_organization_id);
      setIsLoading(true);
      await refreshProfile();
    },
    [refreshProfile],
  );

  const switchOrganization = useCallback(
    async (orgId: string) => {
      setActiveOrganizationId(orgId);
      await refreshProfile();
    },
    [refreshProfile],
  );

  const logout = useCallback(async () => {
    const { refreshToken } = getStoredTokens();
    try {
      await apiRequest('/auth/logout', {
        method: 'POST',
        body: JSON.stringify({ refresh_token: refreshToken, revoke_all: false }),
      });
    } catch {
      // Clear local credentials even if network call fails
    } finally {
      clearStoredTokens();
      setMe(null);
    }
  }, []);

  const hasPermission = useCallback(
    (perm: string) => {
      if (!me) return false;
      if (me.user.is_superadmin) return true;
      return me.permissions.includes(perm);
    },
    [me],
  );

  return (
    <AuthContext.Provider
      value={{
        me,
        isLoading,
        isAuthenticated: Boolean(me),
        hasPermission,
        applyAuthTokens,
        switchOrganization,
        logout,
        refreshProfile,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
