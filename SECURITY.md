# Security Policy

Billentra is developed by JaisTech Innovation.

## Reporting a vulnerability

Please do not disclose security vulnerabilities, exploit details, credentials, tokens, customer data or production database information in public issues or discussions.

Report suspected vulnerabilities privately to the repository owner through an available private GitHub contact channel. Include:

- A concise description of the issue.
- The affected component or route.
- Reproduction steps that do not expose real user data.
- Potential impact and any suggested mitigation.

## Secrets and sensitive data

- Never commit `.env` files containing real values, API keys, access tokens, private keys or production credentials.
- Never commit production databases, customer exports, session files or private backups.
- Rotate any credential that may have been exposed.
- Use least-privilege credentials and separate development, staging and production environments.
- Keep debug mode and development services disabled in production.

## Supported versions

Security fixes are prioritised for the actively maintained development branch. Contact the maintainers if you need clarification about a deployed version.
