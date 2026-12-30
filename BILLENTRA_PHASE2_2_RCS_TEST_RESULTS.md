# Billentra Phase 2.2 — RCS Focused Test Results

Date: 2026-11-30 (Asia/Kolkata)  
Status: **BLOCKED**

## Actual focused result

The shared fresh isolated command is recorded in the Financial results report. It discovered seven tests and completed with:

```text
Ran 7 tests in 5.644s
FAILED (errors=7)
```

RCS labels attempted:

- `RCSFoundationTests.test_consent_controlled_draft_and_cross_tenant_denial`
- `RCSFoundationTests.test_rich_payload_rejects_unknown_action`
- `RCSFoundationTests.test_signed_webhook_is_verified_and_deduplicated`
- `RCSFoundationTests.test_sms_fallback_requires_separate_sms_consent`

Every RCS test stopped in `setUp()` before executing its assertion. Exact failure:

```text
django.db.utils.IntegrityError: UNIQUE constraint failed: accounts_user.email
```

The fixture creates two custom users without distinct email values. This is a test-fixture failure, not a provider, RBM transport, webhook, consent, wallet or SMS operation. No RCS provider call or message dispatch occurred.

## Coverage state

| Requirement | Result |
| --- | --- |
| rich payload / tenant ownership / consent / webhook HMAC / webhook duplicate / fallback consent | blocked before assertion |
| brand-agent verification/launch lifecycle | no complete test |
| adapter mock and capability contract | no complete test |
| conversation/message delivery lifecycle | no complete test |
| opt-out, separate RCS accounting, RBAC | no complete test |

## Provider/accounting boundary

Fresh migration application succeeded for `rcs_messaging.0001_initial`. Static source review remains consistent with no RCS transport and no imports of the cash wallet or SMS wallet services. This is not a substitute for the blocked runtime assertions.

## Frontend

No RCS Messaging Hub URL, template, navigation entry or frontend test currently exists. There is no authenticated route/browser evidence. Frontend: **CONDITIONAL**.

## Safe next action

Fix only test fixture email data, then run RCS labels independently on a newly named disposable DB. Add missing lifecycle, capability, opt-out, accounting-separation and RBAC tests before enabling any RCS UI or provider integration.
