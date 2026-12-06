import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import type { ReactNode } from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { WhatsAppIntegrationPage, WhatsAppOAuthCallbackPage } from './WhatsAppIntegrationPage';

const mocks = vi.hoisted(() => ({
  login: vi.fn(),
  apiRequest: vi.fn(),
  setActiveOrganizationId: vi.fn(),
  getStoredTokens: vi.fn(() => ({ organizationId: 'org-1', accessToken: 'auth-token', refreshToken: null })),
}));

vi.mock('@/services/metaEmbeddedSignup', () => ({
  getEmbeddedSignupConfigId: () => '123456789',
  isTrustedMetaOrigin: (origin: string) => origin === 'https://www.facebook.com',
  loadMetaSdk: async () => ({ init: vi.fn(), login: mocks.login }),
  parseSignupMessage: (value: unknown) => {
    try { const parsed = typeof value === 'string' ? JSON.parse(value) : value; return parsed?.type === 'WA_EMBEDDED_SIGNUP' ? parsed : null; } catch { return null; }
  },
  META_OAUTH_CALLBACK_PATH: '/integrations/whatsapp/callback',
}));
vi.mock('@/services/apiClient', () => ({
  apiRequest: mocks.apiRequest,
  getStoredTokens: mocks.getStoredTokens,
  setActiveOrganizationId: mocks.setActiveOrganizationId,
}));
vi.mock('@/app/AuthContext', () => ({ useAuth: () => ({ me: { active_organization_id: 'org-1' }, hasPermission: () => true }) }));

function renderWithProviders(child: ReactNode, initialPath = '/') {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={queryClient}><MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }} initialEntries={[initialPath]}>{child}</MemoryRouter></QueryClientProvider>);
}

async function beginSignup() {
  renderWithProviders(<WhatsAppIntegrationPage connection={null} loading={false} refresh={vi.fn()} />, '/integrations/whatsapp');
  const pin = await screen.findByLabelText(/two-step verification pin/i);
  fireEvent.change(pin, { target: { value: '123456' } });
  const button = await screen.findByRole('button', { name: /continue with facebook/i });
  fireEvent.click(button);
  await waitFor(() => expect(mocks.login).toHaveBeenCalledOnce());
  return mocks.login.mock.calls[0][0] as (response: unknown) => void;
}

function sendFinish(data: Record<string, unknown>) {
  window.dispatchEvent(new MessageEvent('message', {
    origin: 'https://www.facebook.com',
    data: JSON.stringify({ type: 'WA_EMBEDDED_SIGNUP', event: 'FINISH', data }),
  }));
}

describe('WhatsApp Meta Embedded Signup', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    sessionStorage.clear();
    window.MEDIRECALL_CONFIG = { apiBaseUrl: '/api/v1', metaEmbeddedSignupConfigId: '123456789' };
    mocks.apiRequest.mockResolvedValue({ id: 'integration-1' });
  });

  it('exchanges the OAuth code and asset IDs once using the organization selected at signup', async () => {
    const loginCallback = await beginSignup();
    await act(async () => {
      loginCallback({ authResponse: { code: 'temporary-code' } });
      sendFinish({ waba_id: 'waba-123', phone_number_id: 'phone-456' });
      sendFinish({ waba_id: 'waba-123', phone_number_id: 'phone-456' });
    });
    await waitFor(() => expect(mocks.apiRequest).toHaveBeenCalledOnce());
    expect(mocks.setActiveOrganizationId).toHaveBeenCalledWith('org-1');
    expect(mocks.apiRequest).toHaveBeenCalledWith('/whatsapp/oauth/exchange', expect.objectContaining({
      method: 'POST',
      body: JSON.stringify({ code: 'temporary-code', waba_id: 'waba-123', phone_number_id: 'phone-456', registration_pin: '123456' }),
    }));
    expect(await screen.findByText(/connected successfully/i)).toBeInTheDocument();
  });

  it.each([
    [{ phone_number_id: 'phone-456' }, /did not return a WhatsApp Business Account ID/i],
    [{ waba_id: 'waba-123' }, /did not return a business phone number/i],
  ])('does not exchange when Meta omits required asset data', async (data, expected) => {
    const loginCallback = await beginSignup();
    await act(async () => { loginCallback({ authResponse: { code: 'temporary-code' } }); sendFinish(data); });
    expect(await screen.findByText(expected)).toBeInTheDocument();
    expect(mocks.apiRequest).not.toHaveBeenCalled();
  });

  it('handles user cancellation without submitting the OAuth exchange', async () => {
    await beginSignup();
    await act(async () => { window.dispatchEvent(new MessageEvent('message', {
      origin: 'https://www.facebook.com',
      data: JSON.stringify({ type: 'WA_EMBEDDED_SIGNUP', event: 'CANCEL', data: {} }),
    })); });
    expect(await screen.findByText(/you cancelled WhatsApp setup/i)).toBeInTheDocument();
    expect(mocks.apiRequest).not.toHaveBeenCalled();
  });

  it('stops loading and explains when Facebook authorizes without returning a signup code', async () => {
    const loginCallback = await beginSignup();
    await act(async () => { loginCallback({ authResponse: {}, status: 'connected' }); });
    expect(await screen.findByText(/Facebook authorization completed, but Meta did not return/i)).toBeInTheDocument();
    expect(mocks.apiRequest).not.toHaveBeenCalled();
  });

  it('reports an expired pending signup without calling the backend', async () => {
    const loginCallback = await beginSignup();
    const pending = JSON.parse(sessionStorage.getItem('loop_whatsapp_signup_pending') || '{}');
    pending.startedAt = Date.now() - 11 * 60 * 1000;
    sessionStorage.setItem('loop_whatsapp_signup_pending', JSON.stringify(pending));
    await act(async () => {
      loginCallback({ authResponse: { code: 'temporary-code' } });
      sendFinish({ waba_id: 'waba-123', phone_number_id: 'phone-456' });
    });
    expect(await screen.findByText(/signup session expired/i)).toBeInTheDocument();
    expect(mocks.apiRequest).not.toHaveBeenCalled();
  });

  it('clears the busy state if Meta never returns a callback', async () => {
    renderWithProviders(<WhatsAppIntegrationPage connection={null} loading={false} refresh={vi.fn()} />, '/integrations/whatsapp');
    fireEvent.change(await screen.findByLabelText(/two-step verification pin/i), { target: { value: '123456' } });
    const button = await screen.findByRole('button', { name: /continue with facebook/i });
    vi.useFakeTimers();
    try {
      fireEvent.click(button);
      expect(mocks.login).toHaveBeenCalledOnce();
      await act(async () => { vi.advanceTimersByTime(5 * 60 * 1000); });
      expect(screen.getByText(/did not finish within five minutes/i)).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /continue with facebook/i })).not.toBeDisabled();
    } finally {
      vi.useRealTimers();
    }
  });

  it('shows API failures without losing the organization scope', async () => {
    mocks.apiRequest.mockRejectedValueOnce(new Error('Meta onboarding could not be completed.'));
    const loginCallback = await beginSignup();
    await act(async () => { loginCallback({ authResponse: { code: 'temporary-code' } }); sendFinish({ waba_id: 'waba-123', phone_number_id: 'phone-456' }); });
    expect(await screen.findByText(/Meta onboarding could not be completed/i)).toBeInTheDocument();
    expect(mocks.setActiveOrganizationId).toHaveBeenCalledWith('org-1');
  });

  it('processes the configured OAuth callback route and prevents duplicate submission', async () => {
    sessionStorage.setItem('loop_whatsapp_signup_pending', JSON.stringify({ organizationId: 'org-1', pin: '123456', state: 'state-1', startedAt: Date.now() }));
    renderWithProviders(<Routes><Route path="/integrations/whatsapp/callback" element={<WhatsAppOAuthCallbackPage />} /></Routes>, '/integrations/whatsapp/callback?code=temporary-code&waba_id=waba-123&phone_number_id=phone-456&state=state-1');
    await waitFor(() => expect(mocks.apiRequest).toHaveBeenCalledOnce());
    expect(mocks.setActiveOrganizationId).toHaveBeenCalledWith('org-1');
    expect(await screen.findByText(/connected successfully to the organization selected/i)).toBeInTheDocument();
  });
});
