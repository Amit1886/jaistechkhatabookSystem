# Billentra Phase 2.3 — RBM Provider Onboarding

## Current state

No provider account, service-account credential, brand verification, agent launch, test device or webhook has been configured. Billentra must not report an RCS agent as live.

## Official onboarding sequence

1. Select an authorised RBM partner/operating model and target countries/carriers.
2. Create a brand and agent through the RBM Developer Console or Management API. Google states that agents belong to brands and its Management API requires Service Account authentication. [RBM Management API](https://developers.google.com/business-communications/rcs-business-messaging/guides/management-api/overview)
3. Prepare agent assets, use case, website, privacy policy, terms, consent/opt-out behavior, test evidence and brand point of contact. Brand verification and launch approval are performed by Google, carriers, or both. [Verification and launch](https://developers.google.com/business-communications/rcs-business-messaging/guides/launch), [brand verification](https://developers.google.com/business-communications/rcs-business-messaging/guides/launch/brand-verification)
4. Submit verification and launch only for eligible carrier/country scope. Carrier-managed launches may require a direct agreement. [Launch approval](https://developers.google.com/business-communications/rcs-business-messaging/guides/launch/launch-approval)
5. Configure an HTTPS webhook and preserve the provider client token solely server-side. Google documents `X-Goog-Signature` validation and asynchronous processing/retry requirements. [RBM webhooks](https://developers.google.com/business-communications/rcs-business-messaging/guides/integrate/webhooks)
6. Build provider-specific sandbox tests for capabilities, send API, rich cards, inbound events and delivery/read callbacks. Capability checks must not be inferred from phone numbers; feature/device support varies. [Capability checks](https://developers.google.com/business-communications/rcs-business-messaging/guides/build/capabilities), [rich cards](https://developers.google.com/business-communications/rcs-business-messaging/guides/learn/rich-cards)
7. Enable a tenant only after approval, agent launch, channel-specific consent, rate card, monitoring, incident runbook and explicit user approval.

## Billentra engineering gate

Store opaque provider IDs and encrypted credentials in `RCSProviderAccount`; never in templates, browser payloads or logs. Implement a real adapter only after a provider contract is chosen. Provider status must be callback/API derived; mock/sandbox responses can never mark an agent live.
