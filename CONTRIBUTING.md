# Contributing to Billentra

Thank you for helping improve Billentra, a JaisTech Innovation product.

## Before you start
- Search existing issues and inspect current modules before proposing a duplicate feature.
- For substantial changes, open an issue first to agree on scope and acceptance criteria.
- Never include credentials, customer information, private production URLs or database files in issues or pull requests.

## Development workflow
1. Create a focused branch from the agreed base.
2. Reuse existing models, services, APIs, templates and UI components wherever possible.
3. Keep changes small and explain architectural decisions.
4. Add or update tests for changed behavior.
5. Run relevant checks and document exact commands and outcomes.
6. Open a pull request using the repository template.

## Quality expectations
For backend changes, consider validation, permissions, tenant isolation, transaction boundaries, migrations and error handling.

For UI changes, verify navigation, responsive behavior, loading/empty/error/success states, form validation and role visibility in an authenticated browser where applicable.

For accounting and inventory changes, preserve financial balance, stock movement and audit-traceability invariants. Explain reconciliation evidence.

## Pull requests
- Link the issue or explain why no issue is needed.
- Describe user impact and implementation scope.
- Separate automated test evidence from live browser/UAT evidence.
- Include screenshots only after removing personal and confidential data.
- Document migrations, configuration changes and rollback considerations.

## Security
Report vulnerabilities privately using the process in SECURITY.md. Do not open a public issue containing an exploitable vulnerability.
