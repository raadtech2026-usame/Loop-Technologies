import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from '@/app/App';
import { AuthProvider } from '@/app/AuthContext';

const mocks = vi.hoisted(() => ({ apiRequest: vi.fn() }));

vi.mock('@/services/apiClient', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/services/apiClient')>()),
  apiRequest: mocks.apiRequest,
}));

const storage = new Map<string, string>();
const routes = [
  ['/privacy-policy', /privacy policy/i],
  ['/terms', /terms of service/i],
  ['/data-deletion', /data deletion/i],
  ['/about', /a workspace for organizations/i],
  ['/contact', /contact loop technologies/i],
] as const;

function renderPublicRoute(path: string) {
  const queryClient = new QueryClient();
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[path]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <AuthProvider><App /></AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe('public legal and company pages', () => {
  beforeEach(() => {
    storage.clear();
    vi.stubGlobal('localStorage', {
      getItem: (key: string) => storage.get(key) ?? null,
      setItem: (key: string, value: string) => storage.set(key, String(value)),
      removeItem: (key: string) => storage.delete(key),
      clear: () => storage.clear(),
    });
    mocks.apiRequest.mockReset();
  });

  afterEach(() => vi.unstubAllGlobals());

  it.each(routes)('renders the public %s route without authentication', async (path, heading) => {
    renderPublicRoute(path);
    expect(await screen.findByRole('heading', { name: heading })).toBeInTheDocument();
    expect(screen.queryByText(/loading your workspace/i)).not.toBeInTheDocument();
  });

  it('links all legal and company pages from the mobile-safe footer navigation', async () => {
    renderPublicRoute('/privacy-policy');
    const navigation = screen.getByRole('navigation', { name: /legal and company information/i });
    for (const [path] of routes) {
      expect(within(navigation).getByRole('link', { name: path === '/privacy-policy' ? /privacy policy/i : path === '/terms' ? /terms of service/i : path === '/data-deletion' ? /data deletion/i : path === '/about' ? /about/i : /contact/i })).toHaveAttribute('href', path);
    }
  });

  it('validates and submits a public deletion request without claiming deletion', async () => {
    mocks.apiRequest.mockResolvedValueOnce({
      request_id: '4b1a8dc1-3372-4aec-950f-e5a5fb3b28e0',
      confirmation_code: 'public-reference-code-123456',
      tracking_key: 'private-tracking-key-12345678901234567890',
      status: 'pending',
      message: 'Your request was received for review. This confirmation does not mean data has been deleted.',
    });
    renderPublicRoute('/data-deletion');
    fireEvent.change(await screen.findByLabelText('Name'), { target: { value: 'Example Requester' } });
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'requester@example.com' } });
    fireEvent.change(screen.getByLabelText('Organization (optional)'), { target: { value: 'Example Organization' } });
    fireEvent.click(screen.getByRole('button', { name: /submit request/i }));
    expect(await screen.findByText(/request received for review/i)).toBeInTheDocument();
    expect(screen.getByText(/does not mean data has been deleted/i)).toBeInTheDocument();
    await waitFor(() => expect(mocks.apiRequest).toHaveBeenCalledOnce());
    expect(mocks.apiRequest.mock.calls[0][0]).toBe('/privacy/requests');
    expect(JSON.parse(mocks.apiRequest.mock.calls[0][1].body)).toMatchObject({ request_type: 'data_deletion', full_name: 'Example Requester' });
  });

  it('tracks Meta callback URLs without leaving the tracking key in browser history', async () => {
    window.history.replaceState({}, '', '/data-deletion#request_id=4b1a8dc1-3372-4aec-950f-e5a5fb3b28e0&confirmation_code=public-reference-code-123456&tracking_key=private-tracking-key-12345678901234567890');
    mocks.apiRequest.mockResolvedValueOnce({ status: 'pending', request_type: 'data_deletion', public_note: 'Queued', created_at: '', updated_at: '' });
    renderPublicRoute('/data-deletion');
    await waitFor(() => expect(mocks.apiRequest).toHaveBeenCalledOnce());
    expect(JSON.parse(mocks.apiRequest.mock.calls[0][1].body)).toMatchObject({ confirmation_code: 'public-reference-code-123456', tracking_key: 'private-tracking-key-12345678901234567890' });
    await act(async () => {});
    expect(window.location.hash).toBe('');
  });
});
