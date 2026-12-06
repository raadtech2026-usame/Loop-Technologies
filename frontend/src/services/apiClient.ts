import type { AuthTokenResponse } from '@/types/api';

declare global {
  interface Window {
    MEDIRECALL_CONFIG?: { apiBaseUrl?: string; metaEmbeddedSignupConfigId?: string };
  }
}

const API_BASE = window.MEDIRECALL_CONFIG?.apiBaseUrl || import.meta.env.VITE_API_BASE_URL || '/api/v1';

const ACCESS_KEY = 'medirecall_access_token';
const REFRESH_KEY = 'medirecall_refresh_token';
const ORG_KEY = 'medirecall_active_org_id';

export class ApiError extends Error {
  status: number;
  code: string;

  constructor(message: string, status: number, code = 'api_error') {
    super(message);
    this.status = status;
    this.code = code;
  }
}

export function getStoredTokens() {
  return {
    accessToken: localStorage.getItem(ACCESS_KEY),
    refreshToken: localStorage.getItem(REFRESH_KEY),
    organizationId: localStorage.getItem(ORG_KEY),
  };
}

export function setStoredTokens(
  accessToken: string,
  refreshToken: string,
  organizationId: string | null,
) {
  localStorage.setItem(ACCESS_KEY, accessToken);
  localStorage.setItem(REFRESH_KEY, refreshToken);
  if (organizationId) {
    localStorage.setItem(ORG_KEY, organizationId);
  }
}

export function setActiveOrganizationId(orgId: string) {
  localStorage.setItem(ORG_KEY, orgId);
}

export function clearStoredTokens() {
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
  localStorage.removeItem(ORG_KEY);
}

let refreshInFlight: Promise<string | null> | null = null;

async function tryRefreshAccessToken(): Promise<string | null> {
  const { refreshToken, organizationId } = getStoredTokens();
  if (!refreshToken) return null;

  if (!refreshInFlight) {
    refreshInFlight = (async () => {
      try {
        const res = await fetch(`${API_BASE}/auth/refresh`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            refresh_token: refreshToken,
            organization_id: organizationId || undefined,
          }),
        });
        if (!res.ok) {
          clearStoredTokens();
          return null;
        }
        const data = (await res.json()) as AuthTokenResponse;
        setStoredTokens(
          data.access_token,
          data.refresh_token,
          data.active_organization_id,
        );
        return data.access_token;
      } catch {
        clearStoredTokens();
        return null;
      } finally {
        refreshInFlight = null;
      }
    })();
  }
  return refreshInFlight;
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  retryOnAuth = true,
): Promise<T> {
  const { accessToken, organizationId } = getStoredTokens();
  const headers = new Headers(options.headers);
  if (!headers.has('Content-Type') && options.body && typeof options.body === 'string') {
    headers.set('Content-Type', 'application/json');
  }
  if (accessToken) {
    headers.set('Authorization', `Bearer ${accessToken}`);
  }
  if (organizationId) {
    headers.set('X-Organization-ID', organizationId);
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 401 && retryOnAuth && !path.startsWith('/auth/login')) {
    const newAccess = await tryRefreshAccessToken();
    if (newAccess) {
      return apiRequest<T>(path, options, false);
    }
  }

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    let code = 'api_error';
    try {
      const payload = await res.json();
      if (payload?.error?.message) {
        message = payload.error.message;
        code = payload.error.code || code;
      } else if (payload?.detail) {
        message = typeof payload.detail === 'string' ? payload.detail : JSON.stringify(payload.detail);
      }
    } catch {
      // ignore non-json body
    }
    throw new ApiError(message, res.status, code);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}
