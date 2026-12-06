import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const ACCESS_KEY = 'medirecall_access_token';
const REFRESH_KEY = 'medirecall_refresh_token';
const ORG_KEY = 'medirecall_active_org_id';

describe('API authentication refresh', () => {
  beforeEach(() => {
    vi.resetModules();
    const values = new Map<string, string>();
    vi.stubGlobal('localStorage', {
      getItem: (key: string) => values.get(key) ?? null,
      setItem: (key: string, value: string) => values.set(key, String(value)),
      removeItem: (key: string) => values.delete(key),
      clear: () => values.clear(),
    });
    window.MEDIRECALL_CONFIG = { apiBaseUrl: '/api/v1' };
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('refreshes an expired access token once and retries with the rotated credentials', async () => {
    localStorage.setItem(ACCESS_KEY, 'expired-access-token');
    localStorage.setItem(REFRESH_KEY, 'valid-refresh-token');
    localStorage.setItem(ORG_KEY, 'org-1');
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({ detail: 'expired' }), { status: 401 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({
        access_token: 'fresh-access-token',
        refresh_token: 'rotated-refresh-token',
        expires_in: 900,
        active_organization_id: 'org-1',
      }), { status: 200, headers: { 'Content-Type': 'application/json' } }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ ok: true }), { status: 200, headers: { 'Content-Type': 'application/json' } }));
    vi.stubGlobal('fetch', fetchMock);

    const { apiRequest } = await import('./apiClient');
    await expect(apiRequest<{ ok: boolean }>('/whatsapp/connection')).resolves.toEqual({ ok: true });
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(fetchMock.mock.calls[1][0]).toBe('/api/v1/auth/refresh');
    expect(fetchMock.mock.calls[2][1].headers.get('Authorization')).toBe('Bearer fresh-access-token');
    expect(fetchMock.mock.calls[2][1].headers.get('X-Organization-ID')).toBe('org-1');
    expect(localStorage.getItem(ACCESS_KEY)).toBe('fresh-access-token');
    expect(localStorage.getItem(REFRESH_KEY)).toBe('rotated-refresh-token');
  });

  it('clears an expired session and rejects cleanly when refresh fails', async () => {
    localStorage.setItem(ACCESS_KEY, 'expired-access-token');
    localStorage.setItem(REFRESH_KEY, 'expired-refresh-token');
    localStorage.setItem(ORG_KEY, 'org-1');
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(new Response('{}', { status: 401 }))
      .mockResolvedValueOnce(new Response('{}', { status: 401 }));
    vi.stubGlobal('fetch', fetchMock);

    const { apiRequest, ApiError } = await import('./apiClient');
    await expect(apiRequest('/whatsapp/oauth/exchange', { method: 'POST', body: '{}' })).rejects.toBeInstanceOf(ApiError);
    expect(localStorage.getItem(ACCESS_KEY)).toBeNull();
    expect(localStorage.getItem(REFRESH_KEY)).toBeNull();
    expect(localStorage.getItem(ORG_KEY)).toBeNull();
  });

  it('shares one refresh request across concurrent 401 responses', async () => {
    localStorage.setItem(ACCESS_KEY, 'expired-access-token');
    localStorage.setItem(REFRESH_KEY, 'valid-refresh-token');
    localStorage.setItem(ORG_KEY, 'org-1');
    let resolveRefresh!: (response: Response) => void;
    const pendingRefresh = new Promise<Response>((resolve) => { resolveRefresh = resolve; });
    let protectedCalls = 0;
    const fetchMock = vi.fn((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith('/auth/refresh')) return pendingRefresh;
      protectedCalls += 1;
      if (protectedCalls <= 2) return Promise.resolve(new Response('{}', { status: 401 }));
      return Promise.resolve(new Response(JSON.stringify({ ok: true }), { status: 200, headers: { 'Content-Type': 'application/json' } }));
    });
    vi.stubGlobal('fetch', fetchMock);

    const { apiRequest } = await import('./apiClient');
    const first = apiRequest('/one');
    const second = apiRequest('/two');
    await vi.waitFor(() => expect(fetchMock.mock.calls.filter(([input]) => String(input).endsWith('/auth/refresh'))).toHaveLength(1));
    resolveRefresh(new Response(JSON.stringify({
      access_token: 'fresh-access-token',
      refresh_token: 'rotated-refresh-token',
      expires_in: 900,
      active_organization_id: 'org-1',
    }), { status: 200, headers: { 'Content-Type': 'application/json' } }));
    await expect(Promise.all([first, second])).resolves.toEqual([{ ok: true }, { ok: true }]);
    expect(fetchMock.mock.calls.filter(([input]) => String(input).endsWith('/auth/refresh'))).toHaveLength(1);
  });
});
