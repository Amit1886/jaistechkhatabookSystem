# Billentra RCS Provider Setup Guide

## Prerequisites

1. Choose an authorised Google RBM provider/partner and obtain sandbox access.
2. Establish the tenant’s business authority, brand point of contact, website, privacy policy, terms, opt-out interaction and required carrier/country scope.
3. Create the RBM brand and agent through the approved provider/Google workflow; retain provider-issued opaque IDs and status evidence.
4. Obtain approved sandbox credentials, webhook signing specification and test-device access. Do not put secrets in source code, browser fields or logs.

## Billentra activation checklist

1. Apply `rcs_messaging.0001_initial` only to an expressly approved development environment after backup/review; it is not applied to the active DB by this task.
2. Add a provider adapter that implements the existing `RCSProviderAdapter` contract, with a sandbox-only configuration first.
3. Store credentials and webhook secret only in `RCSProviderAccount` encrypted fields through a privileged server-side configuration workflow.
4. Configure a provider-specific HTTPS callback endpoint with signature verification, timestamp/replay policy, event IDs and size/rate limits.
5. Test agent capability checks, delivery events, inbound events and duplicate webhook behavior with provider sandbox data.
6. Submit verification/launch from the provider workflow. Do not set Billentra records to verified/launched unless a provider response confirms it.
7. Before live enablement, require tenant approval, explicit RCS consent, agent launch for the carrier/country, incident contacts, usage rate card, monitoring and a kill switch.

## Production prohibition

There are no approved live credentials, brand confirmation, agent launch responses or provider callbacks in this project evidence. Real customer messages must not be sent until all preceding controls are independently approved.
