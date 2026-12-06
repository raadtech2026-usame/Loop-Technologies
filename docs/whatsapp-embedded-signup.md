# WhatsApp Embedded Signup

Loop uses Meta's Facebook Login for Business configuration and the WhatsApp Embedded Signup v4 flow.

## Public frontend configuration

Set `META_EMBEDDED_SIGNUP_CONFIG_ID` in the Coolify Compose environment to the v4 configuration ID from Meta Developers. This value is public configuration, not an app secret. The Compose frontend service passes it to the Nginx runtime script, which validates that it contains digits before writing `runtime-config.js`.

The Meta App ID is the public Loop app ID in `frontend/src/services/metaEmbeddedSignup.ts`. The frontend never receives `META_APP_SECRET` or a business access token.

For local Vite development, set `VITE_META_EMBEDDED_SIGNUP_CONFIG_ID` in the developer's local environment. Do not commit local environment files.

## Meta app requirements

In Meta Developers, configure Facebook Login for Business with an Embedded Signup v4 configuration that includes WhatsApp Cloud API and the permissions required for managing and messaging WhatsApp business assets. Add the Loop frontend HTTPS origin to allowed domains and add `https://loop.raadsystems.tech/integrations/whatsapp/callback` to valid OAuth redirect URIs. Subscribe the Meta app to the WhatsApp `messages` webhook field (and `account_update` if business asset update notifications are needed).

Meta's [Embedded Signup implementation guide](https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/implementation/) documents the SDK callback and session event contract. Meta deprecated Embedded Signup v2/v3 on October 15, 2026; use a v4 configuration as described in [Embedded Signup version 4](https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/version-4/).

## Onboarding behavior

The authenticated user starts signup from the currently selected organization. The frontend receives the temporary OAuth code and the WABA and phone number IDs from the Meta SDK, validates the Meta message origin, and posts those values plus the six digit phone registration PIN to the existing OAuth exchange endpoint. The selected organization is restored before the API request, and backend tenant authorization remains authoritative.

The backend exchanges the short-lived code server-to-server, reads the display phone and business profile from Graph API, subscribes the WABA to app webhooks, registers the phone number with the supplied PIN, and saves the encrypted business token in the authenticated organization. The PIN is used only for the registration request and is not saved to the database. Existing manual connection, validation, status display, and disconnect paths remain available.

Meta's [Tech Provider onboarding guide](https://developers.facebook.com/documentation/business-messaging/whatsapp/embedded-signup/onboarding-customers-as-a-tech-provider/) lists the server-side token exchange, WABA webhook subscription, and phone registration steps.
