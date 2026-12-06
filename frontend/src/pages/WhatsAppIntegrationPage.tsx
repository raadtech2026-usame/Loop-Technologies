import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import { apiRequest, getStoredTokens, setActiveOrganizationId } from '@/services/apiClient';
import { getEmbeddedSignupConfigId, isTrustedMetaOrigin, loadMetaSdk, META_OAUTH_CALLBACK_PATH, parseSignupMessage, type FacebookSdk } from '@/services/metaEmbeddedSignup';
import { useAuth } from '@/app/AuthContext';
import { Badge, Button, Card, ErrorAlert, Input, LoadingState, statusTone } from '@/components/ui';
import type { WhatsAppIntegration } from '@/types/api';

const PENDING_SIGNUP_KEY = 'loop_whatsapp_signup_pending';
const CALLBACK_SUBMISSION_KEY = 'loop_whatsapp_callback_submission';
const SIGNUP_WATCHDOG_MS = 5 * 60 * 1000;

function clearTimer(timer: { current: number | null }) {
  if (timer.current !== null) {
    window.clearTimeout(timer.current);
    timer.current = null;
  }
}

interface PendingSignup {
  organizationId: string;
  pin: string;
  state: string;
  startedAt: number;
}

function readPendingSignup(): PendingSignup | null {
  try {
    const raw = sessionStorage.getItem(PENDING_SIGNUP_KEY);
    if (!raw) return null;
    const value = JSON.parse(raw) as Partial<PendingSignup>;
    if (typeof value.organizationId !== 'string' || typeof value.pin !== 'string' || typeof value.state !== 'string' || typeof value.startedAt !== 'number') return null;
    if (Date.now() - value.startedAt > 10 * 60 * 1000) return null;
    return value as PendingSignup;
  } catch {
    return null;
  }
}

async function exchangeSignup(code: string, wabaId: string, phoneNumberId: string, pending: PendingSignup) {
  setActiveOrganizationId(pending.organizationId);
  return apiRequest<WhatsAppIntegration>('/whatsapp/oauth/exchange', {
    method: 'POST',
    body: JSON.stringify({ code, waba_id: wabaId, phone_number_id: phoneNumberId, registration_pin: pending.pin }),
  });
}

export function WhatsAppIntegrationPage({ connection, loading, error, refresh }: {
  connection?: WhatsAppIntegration | null;
  loading: boolean;
  error?: string;
  refresh: () => void;
}) {
  const { me, hasPermission } = useAuth();
  const queryClient = useQueryClient();
  const [sdk, setSdk] = useState<FacebookSdk | null>(null);
  const [sdkError, setSdkError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [pin, setPin] = useState('');
  const signupData = useRef<{ code?: string; codeReceivedAt?: number; wabaId?: string; phoneNumberId?: string; submitted: boolean }>({ submitted: false });
  const finishTimer = useRef<number | null>(null);
  const signupWatchdog = useRef<number | null>(null);
  const configId = getEmbeddedSignupConfigId();
  const canManage = hasPermission('integration:manage');
  const apiBase = window.MEDIRECALL_CONFIG?.apiBaseUrl || import.meta.env.VITE_API_BASE_URL || '/api/v1';
  const webhookUrl = new URL(`${apiBase.replace(/\/$/, '')}/webhooks/whatsapp`, window.location.origin).toString();

  const scheduleIncompleteSignupNotice = useCallback(() => {
    if (finishTimer.current !== null) return;
    finishTimer.current = window.setTimeout(() => {
      finishTimer.current = null;
      const values = signupData.current;
      if (values.submitted) return;
      const hasCode = Boolean(values.code);
      const hasAssets = Boolean(values.wabaId && values.phoneNumberId);
      setBusy(false);
      sessionStorage.removeItem(PENDING_SIGNUP_KEY);
      signupData.current = { submitted: false };
      if (hasCode && !hasAssets) {
        setNotice('Meta returned a signup code but no WhatsApp account and phone IDs. Choose a WhatsApp account and phone number, then finish signup.');
      } else if (!hasCode && hasAssets) {
        setNotice('Meta returned the WhatsApp account details without an exchange code. Reopen signup and choose Finish in Meta.');
      } else {
        setNotice('Facebook closed without completing WhatsApp signup. Complete the business and phone number steps in Meta, then choose Finish.');
      }
    }, 5000);
  }, []);

  useEffect(() => {
    if (!configId) return;
    let active = true;
    void loadMetaSdk().then((loaded) => { if (active) setSdk(loaded); }).catch((loadError: unknown) => {
      if (active) setSdkError(loadError instanceof Error ? loadError.message : 'Meta sign-in could not be loaded.');
    });
    return () => { active = false; };
  }, [configId]);

  const finishExchange = useCallback(async () => {
    const values = signupData.current;
    if (values.submitted || !values.code || !values.wabaId || !values.phoneNumberId) return;
    if (values.codeReceivedAt && Date.now() - values.codeReceivedAt > 25_000) {
      clearTimer(finishTimer);
      clearTimer(signupWatchdog);
      sessionStorage.removeItem(PENDING_SIGNUP_KEY);
      setBusy(false);
      setNotice('Meta’s temporary signup code expired before it could be exchanged. Please start signup again.');
      signupData.current = { submitted: false };
      return;
    }
    const pending = readPendingSignup();
    if (!pending) {
      clearTimer(finishTimer);
      clearTimer(signupWatchdog);
      setBusy(false);
      setNotice('This signup session expired. Start again to safely connect your organization.');
      return;
    }
    values.submitted = true;
    clearTimer(finishTimer);
    clearTimer(signupWatchdog);
    setBusy(true);
    setNotice('Finishing your secure WhatsApp connection…');
    try {
      await exchangeSignup(values.code, values.wabaId, values.phoneNumberId, pending);
      sessionStorage.removeItem(PENDING_SIGNUP_KEY);
      setNotice('WhatsApp connected successfully. This organization can now receive WhatsApp events.');
      await queryClient.invalidateQueries({ queryKey: ['whatsapp-connection'] });
      refresh();
    } catch (exchangeError) {
      values.submitted = false;
      const expired = exchangeError instanceof Error && /code|expired/i.test(exchangeError.message);
      setNotice(expired ? 'Meta’s signup code expired before it could be exchanged. Please connect again.' : exchangeError instanceof Error ? exchangeError.message : 'Unable to finish WhatsApp onboarding. Please try again.');
    } finally {
      setBusy(false);
      values.code = undefined;
      clearTimer(finishTimer);
      clearTimer(signupWatchdog);
    }
  }, [queryClient, refresh]);

  useEffect(() => {
    const onMessage = (event: MessageEvent) => {
      if (!isTrustedMetaOrigin(event.origin)) return;
      const message = parseSignupMessage(event.data);
      if (!message) return;
      if (message.event === 'CANCEL') {
        clearTimer(finishTimer);
        clearTimer(signupWatchdog);
        signupData.current = { submitted: false };
        setBusy(false);
        setNotice('You cancelled WhatsApp setup. You can continue whenever you are ready.');
        sessionStorage.removeItem(PENDING_SIGNUP_KEY);
        return;
      }
      if (message.event === 'ERROR') {
        clearTimer(finishTimer);
        clearTimer(signupWatchdog);
        signupData.current = { submitted: false };
        setBusy(false);
        setNotice('Meta reported an issue during signup. Review the details in the Meta dialog and try again.');
        sessionStorage.removeItem(PENDING_SIGNUP_KEY);
        return;
      }
      if (message.event === 'FINISH_ONLY_WABA' || message.event === 'FINISH_GRANT_ONLY_API_ACCESS') {
        clearTimer(finishTimer);
        clearTimer(signupWatchdog);
        sessionStorage.removeItem(PENDING_SIGNUP_KEY);
        setBusy(false);
        setNotice('Meta completed signup without a business phone number. Restart and choose a WhatsApp Cloud API phone number to connect messaging.');
        return;
      }
      if (!['FINISH', 'FINISH_WHATSAPP_BUSINESS_APP_ONBOARDING'].includes(message.event)) return;
      const waba = message.data?.waba_id;
      const phone = message.data?.phone_number_id;
      if (typeof waba !== 'string' || !waba.trim()) {
        clearTimer(signupWatchdog);
        sessionStorage.removeItem(PENDING_SIGNUP_KEY);
        setBusy(false);
        setNotice('Meta did not return a WhatsApp Business Account ID. Please restart signup and select your account.');
        return;
      }
      if (typeof phone !== 'string' || !phone.trim()) {
        clearTimer(signupWatchdog);
        sessionStorage.removeItem(PENDING_SIGNUP_KEY);
        setBusy(false);
        setNotice('Meta did not return a business phone number. Choose a phone number in the signup flow and try again.');
        return;
      }
      signupData.current.wabaId = waba;
      signupData.current.phoneNumberId = phone;
      if (signupData.current.code) void finishExchange();
      else scheduleIncompleteSignupNotice();
    };
    window.addEventListener('message', onMessage);
    return () => {
      window.removeEventListener('message', onMessage);
      clearTimer(finishTimer);
      clearTimer(signupWatchdog);
    };
  }, [finishExchange, scheduleIncompleteSignupNotice]);

  if (loading) return <LoadingState />;
  if (error) return <ErrorAlert message={error} />;

  const launchSignup = () => {
    if (!sdk || busy) return;
    const organizationId = me?.active_organization_id || getStoredTokens().organizationId;
    if (!organizationId) { setNotice('Select an organization before connecting WhatsApp.'); return; }
    if (!canManage) { setNotice('You need integration management permission to connect WhatsApp.'); return; }
    if (!/^\d{6}$/.test(pin)) { setNotice('Enter a six digit WhatsApp two-step verification PIN to register this phone number.'); return; }

    clearTimer(finishTimer);
    clearTimer(signupWatchdog);
    const pending: PendingSignup = { organizationId, pin, state: crypto.randomUUID(), startedAt: Date.now() };
    sessionStorage.setItem(PENDING_SIGNUP_KEY, JSON.stringify(pending));
    signupData.current = { submitted: false };
    setNotice('Complete the Meta signup window. Keep this tab open while the connection is being secured.');
    setBusy(true);
    signupWatchdog.current = window.setTimeout(() => {
      signupWatchdog.current = null;
      setBusy(false);
      sessionStorage.removeItem(PENDING_SIGNUP_KEY);
      signupData.current = { submitted: false };
      setNotice('Meta signup did not finish within five minutes. Close the Meta window and start again.');
    }, SIGNUP_WATCHDOG_MS);
    try {
      sdk.login((response) => {
        const code = response.authResponse?.code;
        if (code) {
          signupData.current.code = code;
          signupData.current.codeReceivedAt = Date.now();
          if (signupData.current.wabaId && signupData.current.phoneNumberId) void finishExchange();
          else scheduleIncompleteSignupNotice();
        } else {
          clearTimer(finishTimer);
          clearTimer(signupWatchdog);
          setBusy(false);
          setNotice(response.status === 'unknown' || response.status === 'not_authorized'
            ? 'Meta sign-in was cancelled or not authorized. You can try again.'
            : response.authResponse
              ? 'Facebook authorization completed, but Meta did not return the WhatsApp signup code. Complete the WhatsApp setup and choose Finish, then retry.'
              : 'Facebook closed without returning a WhatsApp signup result. Check the Meta signup dialog and try again.');
          sessionStorage.removeItem(PENDING_SIGNUP_KEY);
          signupData.current = { submitted: false };
        }
      }, {
        config_id: configId,
        response_type: 'code',
        override_default_response_type: true,
        extras: { setup: {} },
      });
    } catch {
      clearTimer(finishTimer);
      clearTimer(signupWatchdog);
      setBusy(false);
      sessionStorage.removeItem(PENDING_SIGNUP_KEY);
      setNotice('Meta sign-in could not be opened. Please allow pop-ups and try again.');
    }
  };

  const action = async (path: string) => {
    setBusy(true); setNotice('');
    try {
      await apiRequest(path, { method: 'POST' });
      setNotice(path.endsWith('disconnect') ? 'WhatsApp disconnected.' : 'WhatsApp connection validated.');
      refresh();
    } catch (actionError) {
      setNotice(actionError instanceof Error ? actionError.message : 'Request failed.');
    } finally { setBusy(false); }
  };

  return <Card className="p-6">
    <div className="flex flex-wrap items-start justify-between gap-4"><div><h2 className="font-semibold">Organization WhatsApp Business account</h2><p className="mt-1 text-sm text-slate-500">Credentials are encrypted at rest and scoped to this organization.</p></div>{connection && <Badge tone={statusTone(connection.connection_status)}>{connection.connection_status}</Badge>}</div>
    {connection ? <div className="mt-5 grid gap-4 sm:grid-cols-2"><Info label="Business name" value={connection.business_name}/><Info label="Display phone" value={connection.display_phone_number}/><Info label="WABA ID" value={connection.waba_id}/><Info label="Phone number ID" value={connection.phone_number_id}/><Info label="Webhook" value={connection.webhook_configured?'Configured':'Not configured'}/><Info label="Token expiry" value={connection.token_expires_at?new Date(connection.token_expires_at).toLocaleString():'Not provided'}/><div className="flex flex-wrap gap-2 sm:col-span-2"><Button variant="secondary" loading={busy} onClick={()=>void action('/whatsapp/validate')}>Validate connection</Button><Button variant="danger" loading={busy} onClick={()=>void action('/whatsapp/disconnect')}>Disconnect</Button></div></div> : <div className="mt-5 space-y-5">
      <section className="rounded-xl border border-brand-100 bg-brand-50/60 p-5"><h3 className="font-semibold text-brand-950">Recommended: connect with Meta</h3><p className="mt-1 text-sm leading-6 text-slate-600">Authorize your WhatsApp Business account in Meta. Loop exchanges the temporary signup code on the server and scopes the integration to the selected organization.</p>
        <div className="mt-4 grid gap-3 sm:max-w-md"><Input label="WhatsApp two-step verification PIN" name="whatsapp_registration_pin" type="password" inputMode="numeric" autoComplete="off" maxLength={6} value={pin} onChange={(event) => setPin(event.target.value.replace(/\D/g, '').slice(0, 6))} aria-describedby="whatsapp-pin-help"/><p id="whatsapp-pin-help" className="-mt-2 text-xs text-slate-500">A six digit PIN registers the business phone number with WhatsApp Cloud API. It is held temporarily in this browser session and is not stored by Loop.</p></div>
        <div className="mt-4 flex flex-wrap items-center gap-3"><Button type="button" loading={busy} disabled={!canManage || !configId || !sdk} onClick={launchSignup}>{sdk ? 'Continue with Facebook' : 'Loading Meta sign-in…'}</Button>{!configId && <span role="status" className="text-sm text-amber-800">Meta Embedded Signup configuration is not set up for this frontend.</span>}{sdkError && <span role="alert" className="text-sm text-rose-700">{sdkError}</span>}</div>
      </section>
      <details className="rounded-xl border border-slate-200 p-4"><summary className="cursor-pointer text-sm font-semibold text-slate-700">Connect manually instead</summary><form className="mt-4 grid gap-4 sm:grid-cols-2" onSubmit={async (event)=>{event.preventDefault();const data=Object.fromEntries(new FormData(event.currentTarget).entries());setBusy(true);setNotice('');try{await apiRequest('/whatsapp/connect',{method:'POST',body:JSON.stringify({waba_id:data.waba_id,phone_number_id:data.phone_number_id,display_phone_number:data.display_phone_number,business_name:data.business_name,access_token:data.access_token,verify_with_meta:true})});setNotice('WhatsApp connection updated.');refresh()}catch(connectError){setNotice(connectError instanceof Error?connectError.message:'Unable to save WhatsApp settings.')}finally{setBusy(false)}}}><Input label="Business name" name="business_name" required/><Input label="Display phone number" name="display_phone_number" placeholder="+252…" required/><Input label="WhatsApp Business Account ID" name="waba_id" required/><Input label="Phone number ID" name="phone_number_id" required/><div className="sm:col-span-2"><Input label="Permanent access token" name="access_token" type="password" autoComplete="new-password" required/></div><div className="sm:col-span-2"><Button type="submit" loading={busy} disabled={!canManage}>Connect manually</Button></div></form></details>
    </div>}
    {notice&&<p role="status" aria-live="polite" className="mt-4 text-sm text-brand-700">{notice}</p>}
    <p className="mt-4 rounded-lg bg-slate-50 p-3 text-xs leading-5 text-slate-600">Meta webhook callback URL: <code>{webhookUrl}</code>. Configure this callback and the webhook verification token in Meta Developers. <Link className="font-semibold text-brand-700 underline" to={META_OAUTH_CALLBACK_PATH}>OAuth callback status</Link></p>
  </Card>;
}

export function WhatsAppOAuthCallbackPage() {
  const location = useLocation();
  const queryClient = useQueryClient();
  const [status, setStatus] = useState('Checking the Meta signup result…');
  const started = useRef(false);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    const params = new URLSearchParams(location.search);
    const code = params.get('code');
    const wabaId = params.get('waba_id');
    const phoneNumberId = params.get('phone_number_id');
    const state = params.get('state');
    const providerError = params.get('error');
    const pending = readPendingSignup();
    window.history.replaceState({}, document.title, META_OAUTH_CALLBACK_PATH);

    if (providerError) {
      sessionStorage.removeItem(PENDING_SIGNUP_KEY);
      setStatus('Meta sign-in was cancelled or could not be authorized. Return to WhatsApp settings and try again.');
      return;
    }
    if (!code && !wabaId && !phoneNumberId) {
      setStatus('Meta signup completes in the original WhatsApp settings tab. If that tab was closed or refreshed, start the signup again.');
      return;
    }
    if (!pending || !code || !wabaId || !phoneNumberId || (state && state !== pending.state)) {
      sessionStorage.removeItem(PENDING_SIGNUP_KEY);
      setStatus('The Meta callback is incomplete or expired. Return to WhatsApp settings and start again.');
      return;
    }
    const submission = pending.state;
    if (sessionStorage.getItem(CALLBACK_SUBMISSION_KEY) === submission) {
      setStatus('This Meta callback was already submitted. Check WhatsApp settings for the connection status.');
      return;
    }
    sessionStorage.setItem(CALLBACK_SUBMISSION_KEY, submission);
    void exchangeSignup(code, wabaId, phoneNumberId, pending).then(async () => {
      sessionStorage.removeItem(PENDING_SIGNUP_KEY);
      sessionStorage.removeItem(CALLBACK_SUBMISSION_KEY);
      setStatus('WhatsApp connected successfully to the organization selected when signup began.');
      await queryClient.invalidateQueries({ queryKey: ['whatsapp-connection'] });
    }).catch((callbackError: unknown) => {
      sessionStorage.removeItem(CALLBACK_SUBMISSION_KEY);
      setStatus(callbackError instanceof Error ? callbackError.message : 'Unable to complete WhatsApp onboarding. Start signup again.');
    });
  }, [location.search, queryClient]);

  return <Card className="mx-auto mt-8 max-w-2xl p-6"><h1 className="text-xl font-semibold text-slate-900">WhatsApp setup</h1><p role="status" aria-live="polite" className="mt-3 text-sm leading-6 text-slate-600">{status}</p><Link className="mt-5 inline-flex text-sm font-semibold text-brand-700 underline" to="/integrations/whatsapp">Return to WhatsApp settings</Link></Card>;
}

function Info({label,value}:{label:string;value:string}) { return <div><p className="text-xs font-medium uppercase tracking-wide text-slate-400">{label}</p><p className="mt-1 break-all text-sm font-medium text-slate-800">{value}</p></div>; }
