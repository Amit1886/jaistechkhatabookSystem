# Contributing to Billentra

Thank you for helping improve Billentra, a JaisTech Innovation product.

## Before you start

- Check the existing implementation before adding a new model, endpoint, service or UI component.
- Keep changes focused and compatible with the current application architecture.
- Do not commit secrets, real customer information, database files, local evidence dumps or generated runtime artifacts.
- For larger changes, open an issue or draft pull request first to agree on scope.

## Development workflow

1. Create a feature branch from the agreed base branch.
2. Install dependencies using `requirements.txt`.
3. Configure a local `.env` file; never commit it.
4. Implement the change using existing project conventions.
5. Add or update tests for the affected behaviour.
6. Run relevant tests and migrations checks.
7. Review the final diff for unrelated changes and sensitive files.
8. Open a pull request with context, implementation notes and verification evidence.

## Pull request checklist

- [ ] The change reuses existing services and patterns where practical.
- [ ] Backend validation and permission checks are included.
- [ ] Tenant boundaries and data ownership are respected where applicable.
- [ ] Financial, inventory and audit invariants are preserved where applicable.
- [ ] UI states, validation and responsive behaviour are checked where applicable.
- [ ] Tests and migration checks have been run.
- [ ] No secrets, private data, local databases or generated artifacts are included.
- [ ] Documentation is updated when behaviour or setup changes.

## Commit messages

Use concise, action-oriented messages, for example:

- `feat(commerce): add order-level discount traceability`
- `fix(ledger): prevent duplicate settlement posting`
- `docs: improve local development guide`

## Reporting issues

Provide a clear summary, affected module, expected behaviour, actual behaviour and safe reproduction steps. Redact credentials, personal data and production identifiers.
