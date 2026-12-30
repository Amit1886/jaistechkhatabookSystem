<!--
  JaisTech Innovation | Billentra
  Product documentation and repository landing page.
-->

<p align="center">
  <img src="assets/jaistech-innovation-mark.svg" alt="JaisTech Innovation" width="112" />
</p>

<h1 align="center">Billentra</h1>
<p align="center"><strong>Business Management. Reimagined.</strong></p>
<p align="center">
  A connected business operations platform for commerce, accounting, inventory,
  customer relationships and digital workflows.
</p>

<p align="center">
  <a href="https://github.com/Amit1886/jaistechkhatabookSystem"><img alt="Repository" src="https://img.shields.io/badge/Repository-JaisTech%20Innovation-172B4D?style=for-the-badge&logo=github&logoColor=white"></a>
  <img alt="Python" src="https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white">
  <img alt="Django" src="https://img.shields.io/badge/Django-5.2-092E20?style=for-the-badge&logo=django&logoColor=white">
  <img alt="Status" src="https://img.shields.io/badge/Status-Active%20Development-2563EB?style=for-the-badge">
</p>

<p align="center">
  <strong>Designed and engineered by JaisTech Innovation</strong><br>
  <sub>Engineering digital experiences that move businesses forward.</sub>
</p>

---

## Overview

**Billentra** is a modular business management platform developed by **JaisTech Innovation**. It brings day-to-day business operations into one application, connecting sales, purchasing, inventory, financial records, customer management and business communication workflows.

The platform is built with a Django-based core and supporting services. Its architecture is evolving alongside ongoing product development, integration work and verification.

## Product capabilities

| Domain | What it covers |
|---|---|
| **Commerce & POS** | Sales workflows, orders, invoices, quotations and customer payments |
| **Accounting & Ledger** | Financial entries, party statements, reconciliation and transaction traceability |
| **Inventory & Procurement** | Product catalogue, stock movements, purchasing, goods receipt and supplier workflows |
| **Customer & Business Management** | Party records, CRM workflows, business relationships and operational dashboards |
| **Document Studio** | Configurable document templates, print layouts and PDF-oriented document workflows |
| **Business Messaging** | SMS, WhatsApp and RCS integration foundations with provider configuration |
| **Analytics & AI** | Business insights, automation foundations and AI-assisted capabilities |
| **Platform Administration** | User access, role-based controls, tenant-aware workflows and settings |

> Capabilities are under active development. Availability and production readiness can differ by module and deployment configuration.

## Technology

The repository brings together the following technologies and services:

| Layer | Technologies |
|---|---|
| Application backend | Python, Django 5.2, Django REST Framework |
| API and supporting services | FastAPI |
| Data | SQLite for local development; PostgreSQL support in the deployment stack |
| Background processing | Celery, Redis |
| Event streaming | Kafka-compatible Redpanda |
| Realtime / async foundations | Django Channels, Daphne |
| Frontend | Django templates and application frontend assets |
| Documents & media | ReportLab, xhtml2pdf, Pillow |
| Gateway integrations | Node.js-based messaging gateway |
| Deployment tooling | Docker, Docker Compose, Gunicorn, Uvicorn |

## Repository layout

This is a modular application repository. Major areas include:

- `accounts/` — account, user and dashboard workflows
- `commerce/` — sales and commerce operations
- `ledger/` and `financial_operations/` — accounting and financial workflows
- `inventory_core/` — inventory foundations
- `billing/` — billing and subscription-related workflows
- `crm/` and `leads/` — customer and lead management
- `content_studio/` — content and creative tooling
- `fastapi_service/` — supporting API service
- `khatapro/` — Django project configuration
- `docs/` — supporting project documentation

The repository also contains detailed implementation, verification and architecture reports. Start with the curated references below rather than treating every working report as end-user documentation.

## Documentation

- [Platform architecture](SUPER_APP_ARCHITECTURE.md)
- [Document Design Studio overview](BILLENTRA_DOCUMENT_DESIGN_STUDIO_FINAL_REPORT.md)
- [Security and data-integrity report](BILLENTRA_SECURITY_AND_DATA_INTEGRITY_REPORT.md)
- [Browser end-to-end verification](BILLENTRA_FINAL_BROWSER_E2E_VERIFICATION.md)
- [PostgreSQL verification notes](BILLENTRA_FINAL_POSTGRESQL_VERIFICATION.md)
- [Video Studio feature matrix](VIDEO_STUDIO_FEATURE_MATRIX.md)

## Getting started

### Prerequisites

- Python 3.11
- Git
- pip
- Optional services (depending on the modules being exercised): PostgreSQL, Redis and Docker

### 1. Clone the repository

```bash
git clone https://github.com/Amit1886/jaistechkhatabookSystem.git
cd jaistechkhatabookSystem
```

### 2. Create and activate a virtual environment

**Windows PowerShell**

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux**

```bash
python3.11 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure environment

Copy `.env.example` to `.env`, then set a unique Django secret key and the values required for your local environment.

**Never commit real credentials, API keys, payment secrets, access tokens or production database details.** Keep integrations disabled until their credentials and callback URLs are configured securely.

### 5. Apply migrations and start Django

```bash
python manage.py migrate
python manage.py runserver 127.0.0.1:8080
```

Open [http://127.0.0.1:8080](http://127.0.0.1:8080).

> This is a development quick start, not a production deployment guide. Some integrations and background services require additional configuration. Review the relevant module documentation and deployment files before enabling them.

## Configuration and deployment

- Use environment variables for secrets and deployment-specific settings.
- Use a dedicated PostgreSQL database for production workloads; do not use the development SQLite database as a production database.
- Configure Redis, Celery, ASGI/WSGI workers, static/media storage, HTTPS and backups according to the deployment environment.
- Review `docker-compose.yml` and the files under `deployments/` before using container-based workflows.
- Do not expose development gateways, debug endpoints or local service ports publicly.

## Engineering principles

JaisTech Innovation develops Billentra with an emphasis on:

- **One source of truth** — reuse established domain services and records instead of duplicating business logic.
- **Traceable operations** — keep business, inventory and financial workflows auditable.
- **Secure access** — apply authentication, role-based permissions and tenant-aware data boundaries.
- **Reliable changes** — validate backend behaviour, user-facing workflows and data integrity.
- **Maintainable architecture** — prefer modular improvements that respect existing application patterns.

## Contributing

This repository is actively developed. Before proposing a change:

1. Review the existing module, service, route and UI patterns.
2. Prefer extending existing functionality over introducing duplicate models or endpoints.
3. Include relevant tests and migration notes.
4. Verify both backend behaviour and the user-facing workflow where applicable.
5. Never include real customer data, database files, credentials or private deployment artifacts in a change.

See [Contributing guidelines](CONTRIBUTING.md).

## Security

If you discover a security issue, do not publish exploit details, credentials or sensitive customer data in a public issue. Contact the repository maintainers privately and include a concise description and reproduction context.

See [SECURITY.md](SECURITY.md).

## About JaisTech Innovation

**JaisTech Innovation** builds digital products and technology solutions across software engineering, business automation, digital experiences and AI-enabled workflows.

**Brand promise:** Your vision + Our tech = Digital growth with JaisTech.

---

<p align="center">
  <strong>Billentra</strong> · A JaisTech Innovation product
  <br>
  <sub>Built with purpose. Engineered for business.</sub>
</p>
