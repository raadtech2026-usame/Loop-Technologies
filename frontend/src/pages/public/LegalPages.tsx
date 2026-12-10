import { useCallback, useEffect, useState } from 'react';
import type { FormEvent, ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { apiRequest } from '@/services/apiClient';
import { BrandLogo } from '@/components/BrandLogo';
import { legalPageMetadata } from '@/pages/public/legalPageMetadata';

const UPDATED = 'December 10, 2026';
const PUBLIC_ORIGIN = 'https://loop.raadsystems.tech';

function usePageMetadata(path: keyof typeof legalPageMetadata) {
  useEffect(() => {
    const metadata = legalPageMetadata[path];
    document.title = metadata.title;
    let description = document.querySelector<HTMLMetaElement>('meta[name="description"]');
    if (!description) {
      description = document.createElement('meta');
      description.name = 'description';
      document.head.append(description);
    }
    description.content = metadata.description;
    let canonical = document.querySelector<HTMLLinkElement>('link[rel="canonical"]');
    if (!canonical) {
      canonical = document.createElement('link');
      canonical.rel = 'canonical';
      document.head.append(canonical);
    }
    canonical.href = `${PUBLIC_ORIGIN}${path}`;
  }, [path]);
}

function LegalLayout({
  path,
  children,
}: {
  path: keyof typeof legalPageMetadata;
  children: ReactNode;
}) {
  usePageMetadata(path);
  return (
    <article className="mx-auto max-w-5xl px-4 py-10 sm:px-6 sm:py-14 lg:px-8">
      <div className="mb-8 flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-5">
        <Link to="/" aria-label="Loop Technologies home" className="inline-flex items-center gap-3 rounded-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500">
          <BrandLogo size="sm" />
          <span className="leading-tight"><span className="block font-extrabold text-brand-950">Loop</span><span className="block text-[10px] font-semibold uppercase tracking-[.18em] text-slate-500">Technologies</span></span>
        </Link>
        <nav aria-label="Legal pages" className="flex flex-wrap gap-x-4 gap-y-2 text-sm font-medium">
          <Link className="text-brand-700 underline-offset-4 hover:underline" to="/privacy-policy">Privacy</Link>
          <Link className="text-brand-700 underline-offset-4 hover:underline" to="/terms">Terms</Link>
          <Link className="text-brand-700 underline-offset-4 hover:underline" to="/data-deletion">Data deletion</Link>
          <Link className="text-brand-700 underline-offset-4 hover:underline" to="/contact">Contact</Link>
        </nav>
      </div>
      {children}
      <p className="mt-10 border-t border-slate-200 pt-5 text-xs text-slate-500">Last updated {UPDATED}. These pages describe the current application implementation and should be reviewed by the business owner and legal adviser before use as legal advice.</p>
    </article>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return <section className="mt-8"><h2 className="text-xl font-bold tracking-tight text-brand-950">{title}</h2><div className="mt-3 space-y-3 text-sm leading-7 text-slate-700">{children}</div></section>;
}

function Bullets({ items }: { items: string[] }) {
  return <ul className="list-disc space-y-2 pl-5">{items.map((item) => <li key={item}>{item}</li>)}</ul>;
}

export function PrivacyPolicyPage() {
  return <LegalLayout path="/privacy-policy">
    <header><p className="text-xs font-bold uppercase tracking-[.18em] text-brand-700">Loop Technologies</p><h1 className="mt-2 text-3xl font-extrabold tracking-tight text-brand-950 sm:text-4xl">Privacy Policy</h1><p className="mt-3 max-w-3xl text-sm leading-7 text-slate-600">This notice explains information handled by the Loop organization workspace, including its optional WhatsApp and SMS features. Customers should also give their own contacts any notices required for the records and messages they manage in Loop.</p></header>
    <Section title="Information the service handles"><p>Depending on the organization’s setup and use, Loop may process:</p><Bullets items={[
      'Account information such as a user’s name, email address, optional phone number, password hash, organization memberships, roles, sign-in sessions, and invitation or verification records.',
      'Organization information such as its name, industry, country, language, timezone, contact details, working hours, staff and workspace settings.',
      'Organization records and work items, including names, email addresses, phone numbers, custom attributes, titles, descriptions, schedules, assignments, and notes.',
      'Where an organization uses healthcare features, patient contact details, date of birth, gender, notes, appointment and follow-up details, medication names and instructions, and communication consent records. Organizations decide what they enter.',
      'WhatsApp integration details including the WhatsApp Business Account ID (WABA ID), phone number ID, displayed business phone number, business name, connection status, and an access token. The backend encrypts the WhatsApp access token before saving it. The temporary Meta signup code is exchanged server-to-server and is not saved as an application record; the six-digit phone-registration PIN is sent to Meta and is not stored by Loop.',
      'Message information needed for delivery and status tracking, including recipient phone number, rendered outgoing message text, template name and variables, provider message IDs, timestamps, and delivery or error status. WhatsApp webhook event payloads are persisted and may include inbound message text, sender numbers, message IDs, timestamps, and delivery status details.',
      'Technical and security information including IP addresses and user-agent strings recorded with authentication sessions, IP addresses on audit entries, request IDs, and application error or operational events.',
      'For a signed Meta deletion callback, a one-way hash of the Meta account identifier is retained with the request to deduplicate callback retries; the raw identifier and signed-request body are not stored by this callback.',
    ]} /></Section>
    <Section title="How information is used"><Bullets items={[
      'To create and secure Loop accounts, manage organization workspaces and permissions, and provide records, scheduling, follow-up, reporting, and communication features.',
      'To connect an organization’s WhatsApp Business account, exchange Meta signup codes, send authorized messages, receive webhooks, process delivery states and opt-out keywords, and troubleshoot requested connections.',
      'To operate the application, prevent abuse, maintain service integrity, respond to requests, and meet applicable legal obligations.',
    ]} /><p>When applicable law requires a legal basis, the organization using Loop is responsible for deciding and documenting the basis for personal information it enters and for obtaining any notices or permissions required for its messages. Loop’s own legal role for each data set depends on the facts and the customer agreement; this notice does not assign a legal role that has not been agreed.</p></Section>
    <Section title="WhatsApp, Meta, and SMS"><p>An organization connects its own WhatsApp Business assets through Meta Embedded Signup or the manual connection option. Loop sends the temporary signup code to Meta’s Graph API from the backend and uses the resulting business access token to provide the organization-requested WhatsApp features. Meta and WhatsApp operate their own services under their own terms and privacy information; Loop does not state that Meta is Loop’s processor. Message content and recipient details sent through WhatsApp are received and processed by Meta as part of WhatsApp delivery.</p><p>If an organization enables SMS, the configured provider may be Twilio, Africa’s Talking, or a customer-specified HTTP gateway. The selected provider receives the destination number, message body, and any provider-specific information required to send or report the message. Which provider is enabled is an organization/deployment setting.</p><p>Loop loads Meta’s JavaScript SDK from <code>connect.facebook.net</code> when an authorized user opens WhatsApp setup. The SDK may interact with Meta in accordance with Meta’s own policies and the user’s browser settings.</p></Section>
    <Section title="Storage, access, and service providers"><p>Application records are stored in PostgreSQL and background-job and broker data use Redis in the configured application environment. Workers use the application database and configured integration credentials to process jobs. The repository does not establish the hosting region, backup schedule, disk-encryption configuration, or a complete list of infrastructure subprocessors; the business owner must confirm those details before publication.</p><p>Access is controlled through authenticated accounts, organization membership and role permissions, with additional platform-superadmin access for platform operations. Customer organization users are responsible for granting appropriate access to their team. Meta and whichever SMS provider an organization configures receive the data needed for their respective integration.</p><p>The repository contains a Sentry configuration setting, but no active Sentry SDK initialization was found. No analytics or advertising tracker integration was identified in the frontend dependencies inspected.</p></Section>
    <Section title="Browser storage and logs"><p>The frontend stores access and refresh tokens and the selected organization ID in browser local storage. During WhatsApp signup, the temporary PIN and signup state are held in session storage for the current browser session. Loop does not set an application analytics cookie in the code inspected. The Meta SDK is a third party and may use its own browser storage or cookies.</p><p>Application logs are structured. The logging processor redacts selected secret and contact fields, but database webhook payloads and notification records are separate application data stores and can contain message content and phone numbers. Do not submit passwords, access tokens, or unnecessary sensitive details through contact requests.</p></Section>
    <Section title="Sharing and international transfers"><p>Loop shares information with Meta/WhatsApp and an organization’s selected SMS provider only as needed for the features the organization uses. The service may also rely on the configured hosting environment to operate PostgreSQL, Redis, and application containers. Provider locations are not confirmed in this repository; processing or access from other countries may occur depending on those services. Customers should confirm their own data-transfer requirements and the providers they enable.</p><p>Loop does not sell personal information in the application functionality inspected. Information may also be disclosed when required by law, to protect service security, or as part of a business transfer subject to applicable requirements.</p></Section>
    <Section title="Retention and deletion"><p>The repository has no general retention schedule or automated purge for customer records, notification bodies, webhook payloads, or audit records. Patient archiving hides a patient from active lists but retains the record. Disconnecting WhatsApp clears the saved access token but leaves the integration record and business identifiers. Meta retains data under its own services and policies; disconnecting Loop does not by itself establish that Meta has deleted it.</p><p>Use the <Link className="font-semibold text-brand-700 underline" to="/data-deletion">Data Deletion page</Link> to submit and track a request. Requests are reviewed by an authorized Loop operator; a request is not an automatic deletion command. Some records may need to be retained for security, dispute resolution, legal, or operational obligations. Customer organizations should manage the records they control and may ask Loop to assist with service-held data.</p></Section>
    <Section title="Security"><p>The application implements authenticated sessions, organization-scoped authorization, password hashing, and encryption of WhatsApp access tokens before they are stored. These are specific code-level controls, not a guarantee that every data field is encrypted or that a certification or legal compliance status has been achieved. The repository does not establish infrastructure-level encryption, penetration-test results, or a complete incident-response program.</p></Section>
    <Section title="Privacy rights and children"><p>Depending on applicable law, an individual may have rights to request access, correction, restriction, objection, portability, or deletion. Requests can be submitted through the <Link className="font-semibold text-brand-700 underline" to="/data-deletion">request form</Link>. If the information was entered by an organization, Loop may ask that organization to verify authority or coordinate the response. Loop is a business workspace and is not designed for children to create accounts. Organizations may enter information about minors in their records and must ensure they have the authority and protections required by applicable law.</p></Section>
    <Section title="Changes and contact"><p>We may update this notice as the service or its data practices change. The current version and update date appear on this page. For privacy questions, use the <Link className="font-semibold text-brand-700 underline" to="/contact">Contact page</Link> and select a privacy request. No dedicated privacy officer, legal entity name, mailing address, or support email has been verified in the project records.</p></Section>
  </LegalLayout>;
}

export function TermsPage() {
  return <LegalLayout path="/terms">
    <header><p className="text-xs font-bold uppercase tracking-[.18em] text-brand-700">Loop Technologies</p><h1 className="mt-2 text-3xl font-extrabold tracking-tight text-brand-950 sm:text-4xl">Terms of Service</h1><p className="mt-3 text-sm leading-7 text-slate-600">These terms describe use of the Loop organization workspace and its optional communication integrations. By registering or using a workspace, you agree to these terms on behalf of yourself and, where applicable, the organization you represent.</p></header>
    <Section title="Accounts and eligibility"><p>You must be legally able to accept these terms and use Loop for a business or organization. Provide accurate account and organization information, protect your credentials, and promptly remove access for people who should no longer use the workspace. You are responsible for activity carried out through your account and for ensuring that team members are authorized.</p></Section>
    <Section title="Organization data and responsibilities"><p>Your organization retains responsibility for the information it enters, the people it authorizes to access it, and its instructions to Loop. Use only information you are authorized to provide. Keep records accurate and use appropriate access controls for sensitive information.</p></Section>
    <Section title="Messaging and WhatsApp requirements"><p>Your organization is responsible for obtaining and maintaining any consent, notice, and legal authority required before sending messages. Do not send unsolicited, deceptive, unlawful, or prohibited messages; honor opt-outs and restrictions; and use approved WhatsApp message templates and the WhatsApp Business Platform in accordance with Meta’s applicable terms and policies. Loop records channel consent fields and processes certain opt-out keywords, but it does not independently verify that consent was lawfully obtained. You remain responsible for recipients, message content, timing, template approval, and compliance with applicable messaging and privacy laws.</p><p>Your organization authorizes Loop to use the connected WhatsApp Business account and configured SMS provider to perform the actions you request through the service. Meta and SMS providers are third-party services subject to their own terms and availability.</p></Section>
    <Section title="Acceptable use"><Bullets items={[
      'Do not use Loop to violate law, infringe rights, distribute harmful content, harass people, or send spam.',
      'Do not bypass account permissions, probe or disrupt the service, introduce malicious code, or access another organization’s information.',
      'Do not use communication features to evade provider restrictions, consent requirements, opt-out requests, rate limits, or approved-template rules.',
      'Do not submit credentials or personal information that you are not authorized to use.',
    ]} /></Section>
    <Section title="Plans, trial, and fees"><p>The public product currently describes a 14-day trial and displays monthly plan prices, capacity limits, and message allowances. The application repository contains subscription and plan records, but it does not establish an integrated payment processor. The plan, price, trial, payment method, renewal, and cancellation terms applicable to an organization are those presented to and accepted by that organization at signup or in a separate order or agreement. Confirm the live commercial terms before relying on them.</p></Section>
    <Section title="Intellectual property"><p>Loop and its licensors retain rights in the Loop service, software, and branding. Your organization retains rights in information it supplies and grants Loop permission to process it as needed to operate the service and integrations you choose. Meta and other providers retain rights in their services and marks.</p></Section>
    <Section title="Availability, third parties, suspension"><p>The service may be changed, interrupted, or unavailable, including because of maintenance, network conditions, or third-party platform changes. No uptime commitment is stated in these terms. Loop may restrict or suspend access when reasonably necessary to protect users or the service, address a security or legal risk, or respond to a material violation. You may stop using a workspace and request deletion through the published process.</p></Section>
    <Section title="Disclaimers and limits"><p>To the extent allowed by applicable law, the service is provided without a promise that it will be uninterrupted, error-free, or suitable for a particular purpose. Loop is not a substitute for professional, clinical, legal, or emergency judgment. Nothing in these terms excludes a right or liability that applicable law does not allow to be excluded. To the extent allowed by law, Loop is not liable for indirect or consequential loss arising from use of third-party platforms, messaging delivery, or customer-provided data. The business owner should have this section reviewed for the jurisdictions in which Loop is offered.</p></Section>
    <Section title="Changes and contact"><p>We may revise these terms as the service changes. Continued use after a revised version is published constitutes acceptance only to the extent permitted by applicable law. No governing jurisdiction or registered legal entity is specified here because those details have not been verified. For questions, use the <Link className="font-semibold text-brand-700 underline" to="/contact">Contact page</Link>.</p></Section>
  </LegalLayout>;
}

interface RequestReceipt { request_id: string; confirmation_code: string; tracking_key: string; status: string; message: string }
interface RequestStatus { request_id: string; confirmation_code: string; request_type: string; status: string; public_note?: string | null; created_at: string; updated_at: string }

function RequestForm({ requestType }: { requestType: 'contact' | 'data_deletion' }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [receipt, setReceipt] = useState<RequestReceipt | null>(null);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError('');
    const form = new FormData(event.currentTarget);
    try {
      const result = await apiRequest<RequestReceipt>('/privacy/requests', {
        method: 'POST',
        body: JSON.stringify({
          request_type: requestType,
          full_name: form.get('full_name'),
          email: form.get('email'),
          organization_name: form.get('organization_name') || null,
          message: requestType === 'contact' ? form.get('message') || null : null,
        }),
      });
      setReceipt(result);
      (event.currentTarget as HTMLFormElement).reset();
    } catch (submitError) {
      setError(submitError instanceof Error ? submitError.message : 'The request could not be submitted. Try again later.');
    } finally {
      setBusy(false);
    }
  }
  return <form onSubmit={submit} className="grid gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
    <h2 className="text-lg font-bold text-brand-950">{requestType === 'data_deletion' ? 'Submit a deletion request' : 'Send a message'}</h2>
    <label className="grid gap-1.5 text-sm font-medium text-slate-700">Name<input className="rounded-lg border border-slate-300 px-3 py-2.5" autoComplete="name" name="full_name" minLength={2} maxLength={150} required /></label>
    <label className="grid gap-1.5 text-sm font-medium text-slate-700">Email<input className="rounded-lg border border-slate-300 px-3 py-2.5" autoComplete="email" type="email" name="email" maxLength={255} required /></label>
    <label className="grid gap-1.5 text-sm font-medium text-slate-700">Organization (optional)<input className="rounded-lg border border-slate-300 px-3 py-2.5" autoComplete="organization" name="organization_name" maxLength={200} /></label>
    {requestType === 'contact' && <label className="grid gap-1.5 text-sm font-medium text-slate-700">Message<textarea className="min-h-32 rounded-lg border border-slate-300 px-3 py-2.5" name="message" maxLength={1500} placeholder="Do not include passwords, access tokens, or sensitive customer details." /></label>}
    {error && <p role="alert" className="rounded-lg bg-rose-50 p-3 text-sm text-rose-800">{error}</p>}
    <button disabled={busy} className="rounded-xl bg-brand-700 px-4 py-3 text-sm font-bold text-white hover:bg-brand-800 disabled:opacity-60">{busy ? 'Submitting…' : requestType === 'data_deletion' ? 'Submit request' : 'Send message'}</button>
    {receipt && <div role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-950"><p className="font-bold">Request received for review</p><p className="mt-1">{receipt.message}</p><dl className="mt-3 grid gap-1"><dt className="font-semibold">Reference</dt><dd className="break-all font-mono">{receipt.request_id}</dd><dt className="mt-2 font-semibold">Private tracking code — save this now</dt><dd className="break-all font-mono">{receipt.tracking_key}</dd></dl><p className="mt-3">Use these details in the request status form below. Loop does not currently send automatic email confirmations.</p></div>}
  </form>;
}

function RequestStatusForm() {
  const [status, setStatus] = useState<RequestStatus | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [prefill, setPrefill] = useState({ requestId: '', code: '', trackingKey: '' });
  const check = useCallback(async (requestId: string, code: string, key: string) => {
    setBusy(true);
    setError('');
    try {
      const result = await apiRequest<RequestStatus>('/privacy/requests/status', {
        method: 'POST',
        body: JSON.stringify({ request_id: requestId, confirmation_code: code, tracking_key: key }),
      });
      setStatus(result);
    } catch {
      setStatus(null);
      setError('We could not find that request with the supplied tracking details.');
    } finally {
      setBusy(false);
    }
  }, []);
  useEffect(() => {
    const params = new URLSearchParams(window.location.hash.slice(1));
    const requestId = params.get('request_id') || '';
    const code = params.get('confirmation_code') || '';
    const trackingKey = params.get('tracking_key') || '';
    if (requestId && code && trackingKey) {
      setPrefill({ requestId, code, trackingKey });
      void check(requestId, code, trackingKey);
      window.history.replaceState({}, document.title, `${window.location.pathname}${window.location.search}`);
    }
  }, [check]);
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    void check(String(values.get('request_id') || ''), String(values.get('confirmation_code') || ''), String(values.get('tracking_key') || ''));
  }
  return <section className="mt-8"><h2 className="text-xl font-bold tracking-tight text-brand-950">Check a request</h2><p className="mt-2 text-sm leading-6 text-slate-600">Enter the reference and private tracking code shown when the request was submitted, or supplied by Meta’s deletion callback.</p><form onSubmit={submit} className="mt-4 grid gap-3 rounded-2xl border border-slate-200 bg-white p-5 sm:grid-cols-3"><label className="grid gap-1 text-xs font-semibold text-slate-700">Request reference<input className="min-w-0 rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal" name="request_id" value={prefill.requestId} onChange={(event) => setPrefill((current) => ({ ...current, requestId: event.target.value }))} required /></label><label className="grid gap-1 text-xs font-semibold text-slate-700">Confirmation code<input className="min-w-0 rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal" name="confirmation_code" value={prefill.code} onChange={(event) => setPrefill((current) => ({ ...current, code: event.target.value }))} required /></label><label className="grid gap-1 text-xs font-semibold text-slate-700">Private tracking code<input className="min-w-0 rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal" name="tracking_key" value={prefill.trackingKey} onChange={(event) => setPrefill((current) => ({ ...current, trackingKey: event.target.value }))} required /></label><button disabled={busy} className="rounded-lg bg-slate-100 px-3 py-2 text-sm font-bold text-brand-900 hover:bg-slate-200 disabled:opacity-60 sm:col-span-3">{busy ? 'Checking…' : 'Check status'}</button></form>{error && <p role="alert" className="mt-3 rounded-lg bg-rose-50 p-3 text-sm text-rose-800">{error}</p>}{status && <div role="status" className="mt-3 rounded-xl border border-brand-100 bg-brand-50 p-4 text-sm"><p><span className="font-semibold">Status:</span> {status.status.replaceAll('_', ' ')}</p>{status.public_note && <p className="mt-2">{status.public_note}</p>}<p className="mt-2 text-slate-600">A completed status means the reviewed request was marked complete. It does not identify individual data retained for an applicable legal or security reason.</p></div>}</section>;
}

export function DataDeletionPage() {
  return <LegalLayout path="/data-deletion">
    <header><p className="text-xs font-bold uppercase tracking-[.18em] text-brand-700">Privacy request</p><h1 className="mt-2 text-3xl font-extrabold tracking-tight text-brand-950 sm:text-4xl">Data Deletion</h1><p className="mt-3 max-w-3xl text-sm leading-7 text-slate-600">Use this form to ask Loop Technologies to review and delete information held by the Loop service. Submitting a request does not immediately delete information.</p></header>
    <div className="mt-7 grid gap-7 lg:grid-cols-[1.2fr_.8fr]"><RequestForm requestType="data_deletion"/><aside className="rounded-2xl border border-amber-200 bg-amber-50 p-5 text-sm leading-6 text-amber-950"><h2 className="font-bold">What can be requested</h2><p className="mt-2">You may ask us to review account, organization, contact/record, notification/message, webhook, and WhatsApp integration information held by Loop. If data belongs to a customer organization, its authorized owner may need to verify and coordinate the request.</p><h2 className="mt-5 font-bold">Verification and handling</h2><ol className="mt-2 list-decimal space-y-2 pl-5"><li>We create a request reference and private tracking code. Save both; Loop does not currently send email confirmations.</li><li>An authorized operator reviews identity, authority, organization scope, and affected data. For an organization workspace, use an authenticated owner/admin to establish authority. Do not upload identity documents or customer records in this form.</li><li>For a Meta callback, the signed request is verified, but it does not identify a Loop organization in this implementation. Submit the form with your business name and contact email as well so the request can be matched and verified.</li><li>Use the status form below to see the queue status and any next-step note. A request is not complete until the operator has reviewed and performed any approved action.</li><li>Some records may need to be retained for legal, security, dispute, or operational reasons. The operator will explain any applicable exception in the status note.</li></ol><p className="mt-3">Loop’s current application does not automatically erase account, organization, message, or webhook records when a form is submitted. Disconnecting WhatsApp clears the saved access token but does not delete the integration record or Meta’s copies.</p></aside></div>
    <RequestStatusForm />
    <section className="mt-8 rounded-2xl border border-slate-200 bg-white p-5 text-sm leading-6 text-slate-700"><h2 className="font-bold text-brand-950">Meta account deletion requests</h2><p className="mt-2">The backend accepts Meta’s signed data-deletion callback and records it in the same review queue. The callback validates Meta’s HMAC signature using the server-side App Secret. It does not delete customer or WhatsApp data automatically. The exact callback or instructions URL selected in Meta’s dashboard must be confirmed by the app owner.</p></section>
  </LegalLayout>;
}

export function AboutPage() {
  return <LegalLayout path="/about"><header><p className="text-xs font-bold uppercase tracking-[.18em] text-brand-700">About</p><h1 className="mt-2 text-3xl font-extrabold tracking-tight text-brand-950 sm:text-4xl">A workspace for organizations</h1><p className="mt-4 max-w-3xl text-base leading-7 text-slate-700">Loop Technologies provides a configurable workspace for organizations to manage records, work items, schedules, follow-ups, reports, and communication in one place. Organizations can configure labels and workflows for their own sector, and can connect WhatsApp or SMS integrations where available.</p></header><Section title="How Loop works"><p>Each organization workspace has its own members, access roles, settings, records, and integration connections. Optional healthcare features include patient records, appointments, medications, and follow-ups. The organization controls the information its team enters and the external communication channels it enables.</p><p>This page describes the product based on the current application. It does not represent a claim of Meta approval, business verification, certification, or legal compliance.</p></Section><Section title="Company information"><p>The project identifies the product as Loop Technologies. A registered legal entity name, company registration details, office address, and leadership information were not verified in the project records. See <Link className="font-semibold text-brand-700 underline" to="/contact">Contact</Link> for the available request channel.</p></Section></LegalLayout>;
}

export function ContactPage() {
  return <LegalLayout path="/contact"><header><p className="text-xs font-bold uppercase tracking-[.18em] text-brand-700">Get in touch</p><h1 className="mt-2 text-3xl font-extrabold tracking-tight text-brand-950 sm:text-4xl">Contact Loop Technologies</h1><p className="mt-3 max-w-2xl text-sm leading-7 text-slate-600">Use the form below for a product, business, support, or privacy inquiry. It creates a request for authorized Loop staff to review. No verified support email, telephone number, or office address is currently published.</p></header><div className="mt-7 grid gap-7 lg:grid-cols-[1fr_.8fr]"><RequestForm requestType="contact"/><aside className="rounded-2xl border border-brand-100 bg-brand-50/70 p-5 text-sm leading-6 text-slate-700"><h2 className="font-bold text-brand-950">Before submitting</h2><p className="mt-2">Please do not include passwords, access tokens, private keys, or sensitive customer information. If your message concerns personal data, select the data-deletion process so it can be tracked as a privacy request.</p><Link className="mt-4 inline-flex font-semibold text-brand-700 underline" to="/data-deletion">Open the data deletion page</Link></aside></div></LegalLayout>;
}
