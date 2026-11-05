# Web Intelligence with Parallel

The optional `web_intelligence` app adds explicit public-web research without changing ERP, CRM, POS, billing, inventory, accounting, or authentication behavior. Internal ERP questions remain internal; the feature is invoked only through the research API or the Web Intelligence screen.

## Setup

Set `PARALLEL_API_KEY` in the server environment or `.env`. The key is read server-side and is never returned to templates or API responses. Optional settings are `PARALLEL_API_BASE_URL`, `PARALLEL_API_TIMEOUT_SECONDS`, and `WEB_INTELLIGENCE_RATE_LIMIT`.

## Endpoints

- `POST /api/v1/web-intelligence/search/` with `{ "objective": "...", "search_queries": [] }`
- `POST /api/v1/web-intelligence/extract/` with `{ "url": "https://...", "objective": "..." }`
- `GET /web-intelligence/` for the existing-template research screen

Both API endpoints require the existing authenticated-user flow. Provider requests use the current Parallel `/v1/search` and `/v1/extract` endpoints with the `x-api-key` header.

## Safety and behavior

Extract validates HTTP(S) URLs, resolves hosts, and rejects localhost, private, loopback, link-local, and reserved addresses before calling the provider. Requests have a timeout, are rate-limited per user and operation, and provider errors are converted to a generic 503 response. No results are written into CRM or product records automatically; future enrichment must present explicit user-confirmed suggestions and audit those actions.

Parallel is optional. Without `PARALLEL_API_KEY`, the ERP continues to operate and only web research reports that it is unavailable. Automated tests should mock `ParallelClient` or the provider HTTP call; they must never make real requests.