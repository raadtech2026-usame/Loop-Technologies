# Loop Technologies: data-flow and compliance implementation audit

**Review date:** 10 December 2026
**Scope:** local repository source and configuration templates only. No production database, environment values, Meta dashboard, or deployed instance was inspected.

This is an implementation inventory for business/legal review, not a legal opinion, certification, or statement of Meta approval.

## 1. Data inventory, purpose, storage, and access

| Data | Product purpose | Storage and access visible in code |
| --- | --- | --- |
| User name, email, optional phone, password hash, active/verification state | Accounts, sign-in, membership, support | PostgreSQL user and membership records. Passwords are hashed. Authenticated application users see their own profile and organization-scoped permissions; platform superadmins have platform operations routes. |
| Session refresh-token hash, IP address, user-agent, expiry, revocation and use times | Session rotation, security and session management | PostgreSQL `user_sessions`; the raw refresh token is returned to the browser and stored with the access token in `localStorage`. Session expiry is modeled; no cleanup job was identified. |
| Organization name, industry, country, timezone, language, optional phone/email/address, configuration and staff roles/invitations | Organization workspaces and team access | PostgreSQL, scoped by organization for normal users. Platform administration can access platform-wide organization/user views. |
| Records, contact details, custom attributes, work items, schedules, assignments, notes, appointments, follow-ups and medication schedules | Organization workflow management | PostgreSQL. Flexible workspace records can contain fields chosen by the organization. Optional healthcare modules include patient date of birth, gender, phone numbers, notes, medication names/instructions, appointments, follow-ups and consent records. |
| WhatsApp WABA ID, phone-number ID/display number, business name, connection state and token expiry | Connect and operate an organization’s WhatsApp Business account | PostgreSQL `whatsapp_integrations`. The WhatsApp business access token is encrypted by the application before it is stored. The temporary OAuth code is exchanged server-to-server; the registration PIN is submitted to Meta and is not saved as an integration field. |
| WhatsApp outbound message recipient, rendered body, template name/variables, provider message ID, status, timestamps and provider error details | Send reminders and track delivery/read/failure states | PostgreSQL notification and attempt records; background work is dispatched through Celery/Redis. |
| Incoming WhatsApp webhook JSON, including provider message/status fields and potentially sender phone and message text | Receive Meta events, update delivery status, process opt-out keywords, deduplicate and diagnose events | Full webhook payload is stored in PostgreSQL `whatsapp_webhook_events`; Celery processes the stored event. The worker handles delivery status and selected opt-out words. No automatic event/message purge schedule was found. |
| SMS recipient, body, provider message ID/status/error information and provider integration credentials | Optional SMS reminders and delivery tracking | PostgreSQL notification/integration records. Code supports Twilio, Africa’s Talking and a customer-configured HTTP gateway. Which provider and credential settings are active is deployment/organization-specific and was not inspected. |
| Audit action, actor/resource IDs, organization ID, IP address and metadata | Security and operational audit trail | PostgreSQL `audit_logs`; no retention or purge job was found. |
| IP/request ID and selected operational event fields | Troubleshooting and security | Structured application logs are written to standard output. The logging processor redacts selected key names; this does not redact arbitrary values from database webhook payloads or notification records. |
| WhatsApp signup PIN and temporary signup state | Complete the Meta signup flow | PIN and pending signup details are kept in browser `sessionStorage` during signup and removed on completion/timeout. Access/refresh tokens and selected organization ID are kept in browser `localStorage`. No application analytics cookie was found. The loaded Meta SDK may use Meta-controlled browser storage. |
| Contact/deletion request name, email, optional organization, request message/type, status, tracking-code hash and operator notes | Receive and manually review public requests | New PostgreSQL `public_privacy_requests` queue. The public tracking key is stored as a SHA-256 digest. Meta callback requests store a hash of the Meta subject identifier rather than the raw identifier. Only the superadmin request endpoints expose the queue. |

## 2. Data flow

1. The browser registers, logs in, refreshes sessions and selects an organization through the FastAPI API. The browser stores access/refresh tokens and the selected organization ID in local storage. Normal API requests send the bearer token and organization header; backend tenant permissions remain authoritative.
2. Organization staff create records and communications through organization-scoped API routes. Celery tasks use Redis and the PostgreSQL database for background work.
3. During WhatsApp Embedded Signup, the browser loads Meta’s JavaScript SDK from `connect.facebook.net`, receives the temporary code and WhatsApp asset identifiers, and sends them with the six-digit registration PIN to the authenticated backend exchange route. The backend exchanges the code and calls Meta Graph API to read the business/phone profiles, subscribe the WABA, register the phone, and save the encrypted token against the active organization.
4. Outbound WhatsApp traffic is sent to Meta Graph API. Meta POSTs webhook events to the public backend endpoint; the backend validates the HMAC signature, stores the event payload, and queues Celery for mapped organizations. The worker updates message statuses and applies supported opt-out keywords.
5. If SMS is enabled, the configured adapter sends recipient and message data to Twilio, Africa’s Talking, or a configured HTTP endpoint. Active provider and hosting locations are not established by this source audit.
6. Public contact/deletion forms submit to the privacy API and create a pending request. Users can poll status with the generated reference and private tracking code. Platform superadmins can review/update requests; submitting a request does not delete records.

## 3. Third parties and subprocessors identified in source

- Meta/WhatsApp: Meta JavaScript SDK, Graph API, WhatsApp message delivery, business account registration, and signed deletion callbacks.
- Optional SMS providers: Twilio, Africa’s Talking, or a customer-configured HTTP endpoint. Configuration determines whether any is active.
- PostgreSQL and Redis are application dependencies. The deployment/hosting provider and data region are not established by this audit.
- A Sentry DSN setting exists, but no active Sentry SDK initialization was identified. No analytics/ad-tracker SDK was found in the inspected frontend dependencies.
- No email delivery integration was identified. Registration verification and password reset token creation exist, but automated email delivery is not present in the inspected application.

## 4. Retention and deletion behavior

- No general retention schedule or automated purge was found for users, organization records, messages, webhook payloads, audit logs, or request queue entries.
- Patient archive is a soft archive: the UI explicitly says history is retained. Workspace records/work items also have archive timestamps.
- The WhatsApp disconnect action clears the locally stored encrypted access token and marks the integration disconnected, but retains the integration row and identifiers. It does not prove revocation at Meta or deletion from Meta.
- Existing user-facing delete behavior includes revoking sessions and organization invitations. No complete user-account, organization, message, webhook, or contact erasure workflow existed before this task.
- This task adds a public request queue, status tracking, a superadmin review API, and an HMAC-verified Meta data-deletion callback. It does **not** automate erasure. A verified operator must determine scope and perform/confirm any approved deletion separately. The organization remains responsible for its own customer contact records and source records.

## 5. Gaps and owner confirmation required

1. Confirm the legal entity name, registration/jurisdiction, official support/privacy contact, business address, and any privacy officer details before using these public pages as final legal notices.
2. Confirm applicable jurisdictions, controller/processor roles and agreements, lawful bases, data-subject response periods, and the actual contract and billing terms.
3. Confirm actual hosting provider, database/Redis region, backups, backup retention/deletion, infrastructure encryption, subprocessors, incident response, and cross-border transfer arrangements. These are not inferable from the checked-in source.
4. Set and operate a retention schedule for message bodies/webhook payloads, logs, audit records, sessions, and privacy requests. Current application code does not purge them automatically.
5. Establish an operator procedure and staffing/notification path for the new request queue. No outbound email channel exists; submitters see a confirmation/tracking code and can check a public status note.
6. A Meta callback does not identify a Loop organization in this implementation. The callback stores a one-way hash of Meta’s signed user identifier; the requester may need to submit organization/business contact details separately so an operator can verify scope.
7. Confirm the Meta app’s actual data-deletion setting. Meta’s current public app-setup documentation describes a data deletion URL containing instructions or a callback; this repository implements the callback at `/api/v1/privacy/meta-data-deletion` and publishes `/data-deletion` as instructions. No Meta dashboard setting was inspected or changed.
8. Review the patient-consent defaults and customer workflow. The API/model has a WhatsApp opt-in default, while Loop cannot independently verify that an organization obtained valid consent. The policy and terms therefore place messaging consent responsibility on the customer.
9. Review the public-facing language with qualified counsel. No Meta approval, Tech Provider verification, GDPR certification, or other certification is claimed by this report or the pages.
