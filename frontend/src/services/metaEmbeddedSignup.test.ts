import { beforeEach, describe, expect, it, vi } from 'vitest';
import { getEmbeddedSignupConfigId, isTrustedMetaOrigin, loadMetaSdk, META_APP_ID, META_GRAPH_API_VERSION, parseSignupMessage } from './metaEmbeddedSignup';

describe('Meta Embedded Signup SDK helpers', () => {
  beforeEach(() => {
    document.head.querySelector('#facebook-jssdk')?.remove();
    delete window.FB;
    delete window.fbAsyncInit;
    window.MEDIRECALL_CONFIG = { metaEmbeddedSignupConfigId: '123456789012345' };
    vi.resetModules();
  });

  it('loads the official SDK asynchronously and initializes the configured public app', async () => {
    const sdkPromise = loadMetaSdk();
    const script = document.querySelector<HTMLScriptElement>('#facebook-jssdk');
    expect(script?.src).toBe('https://connect.facebook.net/en_US/sdk.js');
    expect(script?.async).toBe(true);
    const init = vi.fn();
    const login = vi.fn();
    window.FB = { init, login };
    window.fbAsyncInit?.();
    await expect(sdkPromise).resolves.toBe(window.FB);
    expect(init).toHaveBeenCalledWith({ appId: META_APP_ID, autoLogAppEvents: true, xfbml: false, version: META_GRAPH_API_VERSION });
  });

  it('reads the existing public configuration id without requiring a secret', () => {
    expect(getEmbeddedSignupConfigId()).toBe('123456789012345');
  });

  it('parses Meta signup events represented as JSON text or objects', () => {
    const message = { type: 'WA_EMBEDDED_SIGNUP', event: 'FINISH', data: { waba_id: 'waba', phone_number_id: 'phone' } };
    expect(parseSignupMessage(JSON.stringify(message))).toEqual(message);
    expect(parseSignupMessage(message)).toEqual(message);
    expect(parseSignupMessage('{invalid')).toBeNull();
  });

  it('accepts only Facebook origins, not lookalike domains', () => {
    expect(isTrustedMetaOrigin('https://www.facebook.com')).toBe(true);
    expect(isTrustedMetaOrigin('https://evilfacebook.com')).toBe(false);
    expect(isTrustedMetaOrigin('not a url')).toBe(false);
  });
});
