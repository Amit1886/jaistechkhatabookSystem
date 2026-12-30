# Documentation

Welcome to the Billentra engineering documentation.

## Start here
- [Project overview and setup](../README.md)
- [Contributing guidelines](../CONTRIBUTING.md)
- [Security policy](../SECURITY.md)

## Engineering reports
The repository contains detailed implementation, verification, architecture and acceptance reports. Use the root-level `BILLENTRA_*.md` and `STEP*.md` reports for feature-specific evidence.

## Working principles
- Inspect existing architecture before changing code.
- Preserve tenant isolation, authorization and financial/inventory invariants.
- Prefer existing services, models, APIs and UI patterns over duplicate implementations.
- Distinguish automated test evidence from authenticated browser/UAT evidence.
- Never commit secrets, customer data, local databases or generated runtime artifacts.
