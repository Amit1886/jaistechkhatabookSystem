"""
Shared concurrency, SQLite write-serialization, and auditable failure helpers.

Zero schema migrations required:
- On PostgreSQL (production), workflows rely on real `select_for_update()` row locks
  acquired in canonical parent-to-child order.
- On SQLite (local/desktop/test), Django's `.select_for_update()` is a silent no-op and
  transactions begin in DEFERRED mode. Issuing an immediate no-op `UPDATE` inside
  `transaction.atomic()` upgrades the SQLite connection to a `RESERVED` write lock right
  away so concurrent threads/requests serialize cleanly instead of racing past boolean flags.
"""

from __future__ import annotations

import logging
import random
import time
from typing import Any, Callable, TypeVar

from django.db import OperationalError, connections, transaction

logger = logging.getLogger(__name__)

T = TypeVar("T")

SQLITE_LOCK_MAX_RETRIES = 6
SQLITE_LOCK_BASE_DELAY_SECONDS = 0.04


def is_sqlite(using: str = "default") -> bool:
    """Return True when the configured database backend is SQLite."""
    return connections[using].vendor == "sqlite"


def _is_sqlite_lock_error(exc: BaseException) -> bool:
    msg = str(exc).lower()
    return "locked" in msg or "busy" in msg


def run_with_sqlite_lock_retry(
    fn: Callable[[], T],
    *,
    max_retries: int = SQLITE_LOCK_MAX_RETRIES,
    base_delay: float = SQLITE_LOCK_BASE_DELAY_SECONDS,
    using: str = "default",
) -> T:
    """
    Execute `fn` with bounded exponential backoff when SQLite raises transient lock contention.

    Never retries inside an active outer atomic block (where rolling back a savepoint only
    does not release SQLite's connection transaction lock) or on non-lock errors.
    """
    attempt = 0
    while True:
        try:
            return fn()
        except OperationalError as exc:
            conn = connections[using]
            can_retry = (
                conn.vendor == "sqlite"
                and not conn.in_atomic_block
                and _is_sqlite_lock_error(exc)
                and attempt < max_retries
            )
            if not can_retry:
                raise
            attempt += 1
            delay = base_delay * (2 ** (attempt - 1)) + random.uniform(0.005, 0.025)
            logger.warning(
                "SQLite write lock contention detected (attempt %s/%s); retrying in %.3fs: %s",
                attempt,
                max_retries,
                delay,
                exc,
            )
            time.sleep(delay)


def sqlite_acquire_write_lock(
    model_cls,
    filters: dict[str, Any],
    *,
    noop_update: dict[str, Any],
    using: str = "default",
) -> int:
    """
    Immediately promote a SQLite `transaction.atomic()` block to a RESERVED write lock.

    Must be called at the start of an atomic block BEFORE inspecting workflow flags.
    On PostgreSQL this returns cleanly without an extra write statement because
    `.select_for_update()` enforces true row-level locking.
    """
    if not is_sqlite(using=using):
        return 0
    return model_cls.objects.using(using).filter(**filters).update(**noop_update)


def record_posting_failure(
    source_label: str,
    source_id: int | None,
    exc: BaseException,
    *,
    owner=None,
) -> None:
    """
    Record an auditable log entry (and non-fatal error telemetry if applicable)
    when a financial or stock posting callback fails.
    """
    logger.error(
        "AUDIT_POSTING_FAILURE source=%s id=%s owner_id=%s error_type=%s detail=%s",
        source_label,
        source_id,
        getattr(owner, "id", owner),
        type(exc).__name__,
        str(exc),
    )
    if owner is not None and source_id is not None:
        try:
            from procurement.models import AITrainingLog

            # Write best-effort telemetry in its own savepoint when safe
            with transaction.atomic():
                AITrainingLog.objects.create(
                    owner=owner,
                    event_type=AITrainingLog.EventType.VALIDATION_WARNING,
                    reference_type=source_label[:100],
                    reference_id=int(source_id),
                    payload={
                        "audit_kind": "posting_failure",
                        "error_type": type(exc).__name__,
                        "error_message": str(exc)[:500],
                    },
                )
        except Exception:
            # Telemetry must never mask the primary posting error or signal traceback.
            logger.debug("Optional AITrainingLog failure telemetry skipped for %s #%s", source_label, source_id)
