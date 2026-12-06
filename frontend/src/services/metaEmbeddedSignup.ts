export const META_APP_ID = '1179566127920447';
export const META_GRAPH_API_VERSION = 'v27.0';
export const META_OAUTH_CALLBACK_PATH = '/integrations/whatsapp/callback';
const SDK_URL = 'https://connect.facebook.net/en_US/sdk.js';

export interface MetaSignupSessionMessage {
  type: 'WA_EMBEDDED_SIGNUP';
  event: string;
  data?: Record<string, unknown>;
}

export interface FacebookLoginResponse {
  authResponse?: { code?: string } | null;
  status?: string;
}

export interface FacebookSdk {
  init(options: { appId: string; autoLogAppEvents: boolean; xfbml: boolean; version: string }): void;
  login(
    callback: (response: FacebookLoginResponse) => void,
    options: {
      config_id: string;
      response_type: 'code';
      override_default_response_type: true;
      extras: { setup: Record<string, never> };
    },
  ): void;
}

declare global {
  interface Window {
    FB?: FacebookSdk;
    fbAsyncInit?: () => void;
  }
}

let sdkPromise: Promise<FacebookSdk> | null = null;
let initializedFor: string | null = null;

export function getEmbeddedSignupConfigId(): string {
  return window.MEDIRECALL_CONFIG?.metaEmbeddedSignupConfigId?.trim()
    || import.meta.env.VITE_META_EMBEDDED_SIGNUP_CONFIG_ID?.trim()
    || '';
}

export function loadMetaSdk(): Promise<FacebookSdk> {
  if (window.FB && initializedFor === META_APP_ID) return Promise.resolve(window.FB);
  if (sdkPromise) return sdkPromise;

  sdkPromise = new Promise<FacebookSdk>((resolve, reject) => {
    const initialize = () => {
      if (!window.FB) {
        sdkPromise = null;
        reject(new Error('Meta could not initialize. Check that the Facebook SDK is available.'));
        return;
      }
      try {
        window.FB.init({
          appId: META_APP_ID,
          autoLogAppEvents: true,
          xfbml: false,
          version: META_GRAPH_API_VERSION,
        });
        initializedFor = META_APP_ID;
        resolve(window.FB);
      } catch {
        sdkPromise = null;
        reject(new Error('Meta could not initialize. Please reload and try again.'));
      }
    };

    window.fbAsyncInit = initialize;
    const existing = document.getElementById('facebook-jssdk') as HTMLScriptElement | null;
    if (existing) {
      if (window.FB) initialize();
      else existing.addEventListener('error', () => {
        sdkPromise = null;
        reject(new Error('Meta sign-in could not be loaded. Check your connection and try again.'));
      }, { once: true });
      return;
    }

    const script = document.createElement('script');
    script.id = 'facebook-jssdk';
    script.async = true;
    script.defer = true;
    script.crossOrigin = 'anonymous';
    script.src = SDK_URL;
    script.onerror = () => {
      sdkPromise = null;
      reject(new Error('Meta sign-in could not be loaded. Check your connection and try again.'));
    };
    document.head.appendChild(script);
  });
  return sdkPromise;
}

export function parseSignupMessage(value: unknown): MetaSignupSessionMessage | null {
  let parsed = value;
  if (typeof value === 'string') {
    try {
      parsed = JSON.parse(value);
    } catch {
      return null;
    }
  }
  if (!parsed || typeof parsed !== 'object') return null;
  const message = parsed as Partial<MetaSignupSessionMessage>;
  if (message.type !== 'WA_EMBEDDED_SIGNUP' || typeof message.event !== 'string') return null;
  return message as MetaSignupSessionMessage;
}

export function isTrustedMetaOrigin(origin: string): boolean {
  try {
    const host = new URL(origin).hostname.toLowerCase();
    return host === 'facebook.com' || host.endsWith('.facebook.com');
  } catch {
    return false;
  }
}
