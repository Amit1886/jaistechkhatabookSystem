# BILLENTRA — Database Investigation Report

**Scope:** read-only configuration and Git-metadata inspection only. No database was opened, queried, migrated, copied, or modified.

## Final status

**BLOCKED — DATABASE IDENTITY / DUPLICATE INVESTIGATION REQUIRED**

The intended deployment database is not positively identified, and no explicitly read-only database access was provided. Per the investigation guardrails, no database query was attempted. Duplicate counts and IDs are therefore unavailable; this is not evidence that duplicates exist or do not exist.

## Database identity and configuration evidence

- The current PowerShell process has no `DATABASE_URL`, `SQLITE_PATH`, `KP_APP_DATA_DIR`, or `DESKTOP_MODE` value set. Values of other environment variables were not printed.
- The canonical `.env` file has no `DATABASE_URL`, `SQLITE_PATH`, `KP_APP_DATA_DIR`, or `DESKTOP_MODE` entry.
- `khatapro/settings.py` loads only the repository-root `.env`. If no URL/path is configured and the app runs in its ordinary non-desktop mode, its fallback is SQLite at `BASE_DIR\db.sqlite3`. This describes the local default path, **not proof that this is the intended deployment database**.
- `.env.staging` contains a `DATABASE_URL` with the `postgresql` scheme. The application settings do not load `.env.staging` directly.
- The root `docker-compose.yml` references `.env.example`, which has no `DATABASE_URL` or `SQLITE_PATH` entry, and defines a PostgreSQL service. A separate `backend\deployment\docker-compose.jaistech.yml` declares a `DATABASE_URL` with the `postgres` scheme.
- No evidence inspected establishes which environment file, Compose file, launch command, or database is selected for the intended deployment.

**Database identity/engine:** unknown for the intended deployment. Local fallback is SQLite; PostgreSQL is present in staging/deployment configuration. No target database connection was made.

## `db.sqlite3` provenance

- Current Git status: `M db.sqlite3`.
- Git index metadata lists the tracked path with an empty indexed blob. The path is not reported as ignored.
- Git history contains commits that touched the path, but does not establish when the current working-tree change occurred.
- The prior Batch B closure report also records the file as modified, but provides no pre-Batch-B status evidence.

**Provenance: UNKNOWN.** No database contents, records, hashes, or database file data were inspected.

## Duplicate quotation-order references

**Not queried.** The target identity is unresolved and read-only access has not been explicitly established. Consequently, counts of null and non-null quotation references and any duplicate quotation IDs/counts are **unavailable**.

Do not run the Batch B migration against a deployment database until its identity and approved read-only investigation path are confirmed. If an approved read-only investigation later finds duplicates, stop and obtain a reconciliation policy; do not repair records as part of this task.

## Migration compatibility assessment

Migration 0031 first runs a read-only grouped count of non-null `Order.quotation` references. If duplicates exist, it raises before the schema operations. It then declares a conditional unique constraint on non-null quotation references. No records are deleted, merged, reassigned, or updated by the preflight.

The previous Batch B report records that the migration/test suite ran against isolated SQLite. That supports the SQLite test configuration only; it does not verify the intended deployment engine. Conditional uniqueness requires backend support for partial unique indexes. PostgreSQL is a configuration candidate and supports this feature in principle, but the migration was not generated/applied or constraint-introspected against a PostgreSQL target during this investigation. The migration has no explicit backend-capability fail-fast guard. **Enforcement on the intended engine is not verified.**

No migration or schema inspection was run against any active database.

## Exact commands and inspections

Git commands run from the repository root:

```powershell
git status --short -- db.sqlite3
git ls-files --stage -- db.sqlite3
git check-ignore -v db.sqlite3
git --no-pager log --oneline --all -- db.sqlite3
git diff --summary -- db.sqlite3
```

Source/config searches executed with the `rg` search tool (paths and patterns):

- `pattern="DATABASE_URL|SQLITE_PATH|DESKTOP_DATA_DIR|db\\.sqlite3|DATABASES\\s*="`, `paths="<repository root>"`, `glob="{*.yml,*.yaml,*.toml,*.ini,*.cfg,Dockerfile*,Procfile,*.py,*.md}"`, `output_mode="files_with_matches"`.
- `pattern="Skip|skip|Share|share|Print|print|order_detail|submit_action|quotation_id|source_quotation_item_id"`, `paths="commerce/templates/commerce/add_order_smooth.html, commerce/templates/commerce/order_detail.html, static/js/add_order_pc_busy.js"`, `output_mode="content"`, `-n=true`.
- `pattern="source_order_item|discount_amount|tax_percent|rate|initial_items|SalesVoucherItem"`, `paths="commerce/views.py, commerce/models.py"`, `output_mode="content"`, `-n=true`.

PowerShell configuration probes inspected selector presence and emitted only URI schemes, environment-file names, image families, or Boolean path comparisons. They covered process environment keys `DATABASE_URL`, `SQLITE_PATH`, `KP_APP_DATA_DIR`, `DESKTOP_MODE`, `APP_DATA_DIR`, `LOCALAPPDATA`, and `APPDATA`; selector keys in `.env`, `.env.example`, and `.env.staging`; and Compose references in `docker-compose.yml` and `backend\deployment\docker-compose.jaistech.yml`. Credential and host values were suppressed.

## Limitations and unresolved blockers

- No intended deployment target was explicitly selected; multiple SQLite and PostgreSQL configurations exist.
- No explicit read-only connection or credentials were provided. No attempt was made to connect.
- `db.sqlite3` modification provenance remains unknown.
- Active-database duplicate counts and IDs remain unknown.
- Partial unique constraint enforcement was not verified on the intended engine.

**No source code or database was modified.** Only this requested report was created. No database query, `migrate`, or `makemigrations` command was run.
