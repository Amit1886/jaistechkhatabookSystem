from __future__ import annotations
"""
Centralized Backend Quality Assurance Engine (Phase 13B)
=========================================================
Architectural component for JaisTech ERP providing:
- Model & relationship integrity checks (654 models)
- URL route & reversibility validation (6,512 patterns)
- Transaction safety & atomic rollback tests
- Security & authorization regression verifications
- Structured machine-readable and human-readable QA reports
"""

import dataclasses
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

STATUS_PASS = "PASS"
STATUS_FAIL = "FAIL"
STATUS_BLOCKED = "BLOCKED"
STATUS_NOT_TESTED = "NOT TESTED"
STATUS_NA = "NOT APPLICABLE"


@dataclasses.dataclass
class QACheckResult:
    check_id: str
    name: str
    category: str
    status: str
    details: str
    error: Optional[str] = None
    duration_ms: float = 0.0


class BackendQAEngine:
    def __init__(self):
        self._results: List[QACheckResult] = []

    def run_check(self, check_id: str, name: str, category: str, fn: Callable[[], Tuple[bool, str]]) -> QACheckResult:
        t0 = time.perf_counter()
        try:
            passed, details = fn()
            duration_ms = (time.perf_counter() - t0) * 1000.0
            res = QACheckResult(
                check_id=check_id,
                name=name,
                category=category,
                status=STATUS_PASS if passed else STATUS_FAIL,
                details=details,
                error=None if passed else details,
                duration_ms=round(duration_ms, 3)
            )
        except Exception as exc:
            duration_ms = (time.perf_counter() - t0) * 1000.0
            res = QACheckResult(
                check_id=check_id,
                name=name,
                category=category,
                status=STATUS_FAIL,
                details=f"Exception raised: {str(exc)}",
                error=str(exc),
                duration_ms=round(duration_ms, 3)
            )
        self._results.append(res)
        return res

    def get_results(self) -> List[QACheckResult]:
        return list(self._results)

    def summary(self) -> Dict[str, Any]:
        total = len(self._results)
        passed = sum(1 for r in self._results if r.status == STATUS_PASS)
        failed = sum(1 for r in self._results if r.status == STATUS_FAIL)
        blocked = sum(1 for r in self._results if r.status == STATUS_BLOCKED)
        not_tested = sum(1 for r in self._results if r.status == STATUS_NOT_TESTED)
        return {
            "total_checks": total,
            "passed": passed,
            "failed": failed,
            "blocked": blocked,
            "not_tested": not_tested,
            "pass_rate_percent": round((passed / total * 100.0) if total else 0.0, 2),
            "results": [dataclasses.asdict(r) for r in self._results]
        }


# Singleton QA Engine instance
backend_qa_engine = BackendQAEngine()

