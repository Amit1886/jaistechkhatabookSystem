from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class CapabilityResult:
    capable: bool
    reason: str
    features: frozenset[str] = frozenset()


class RCSProviderAdapter(Protocol):
    """Contract only. No live provider adapter is registered in Phase 2."""

    def discover_capability(self, *, agent_id: str, recipient: str) -> CapabilityResult: ...
    def verify_webhook(self, *, body: bytes, signature: str) -> bool: ...
