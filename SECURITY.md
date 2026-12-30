# Security Policy

Billentra is developed by JaisTech Innovation. We take the security of business, financial and customer data seriously.

## Reporting a vulnerability
Do not disclose suspected vulnerabilities publicly. Contact the repository owner through a private GitHub security advisory, if enabled, or another verified private contact channel. Do not send secrets or customer data in a public issue.

Please include:
- A concise description and affected component.
- Reproduction steps using a local or synthetic test environment.
- Potential impact and suggested mitigation, if known.
- A safe way to follow up.

## Credential hygiene
- Treat any credential committed to Git as compromised, even if later removed from a file.
- Revoke or rotate exposed API keys, passwords, webhook secrets and tokens with their provider.
- Remove secrets from active branches and, where warranted, coordinate a carefully planned history rewrite.
- Never commit .env files, local databases, customer exports, browser profiles, session tokens or backups.
- Use a secrets manager or environment variables for deployment credentials.

## Data handling
Use synthetic data for development and tests. Sanitize logs, screenshots, crash reports and diagnostic bundles before sharing.

## Supported versions
Security fixes are prioritized for the actively maintained development branch. Deployment operators should track approved releases and apply security updates promptly.
