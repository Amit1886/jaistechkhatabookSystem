# WhatsApp and Shiprocket local setup

Run Django from the project root: `C:\Users\hp\Pictures\gethub project\jaistechkhatabookSystem`.

## WhatsApp

`khatapro.settings` loads the root `.env`; a standalone `python -c` command
does not load dotenv. The local QR gateway uses `WA_GATEWAY_BASE_URL`,
`WA_GATEWAY_API_KEY`, `WA_SESSION_ID`, and optional `WA_GATEWAY_AUTOSTART`.
It deliberately refuses an UltraMsg URL. Configure UltraMsg through its own
authorised account settings instead; it does not provide the local QR protocol.

## Shiprocket sandbox serviceability

The sandbox demo is disabled by default. Configure a newly rotated API-user
credential locally in authorised vendor Shipping Settings, then enable
**read-only sandbox serviceability** for that tenant. Set
`SHIPROCKET_SANDBOX_ALLOWED_HOSTS` to the exact provider-issued non-production
hostname. Never add a production Shiprocket hostname there.

The UI only performs `POST /v1/external/auth/login` followed by
`GET /v1/external/courier/serviceability/` with the selected test inputs. It
cannot create an order, shipment, AWB, label, or pickup. Shiprocket's published
API documents a bearer-token login and the serviceability endpoint; confirm the
account's actual non-production host before any operator runs the UI action.

Run mocked checks with:

` .venv\\Scripts\\python.exe manage.py test storefront.tests_shiprocket_sandbox whatsapp.hub.tests.test_api_connector --settings=khatapro.test_settings`

Mocked success is not real-provider verification. A real sandbox result remains
unverified until an operator explicitly enables the tenant sandbox configuration
and runs the UI action using rotated local credentials.
