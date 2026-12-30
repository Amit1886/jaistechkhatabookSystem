from __future__ import annotations

from typing import Any

import requests
from django.conf import settings


class ParallelError(Exception):
    """Provider failure safe to expose as a generic feature-unavailable state."""


class ParallelClient:
    def __init__(self, api_key: str | None = None):
        self.api_key = (api_key or settings.PARALLEL_API_KEY).strip()
        self.base_url = settings.PARALLEL_API_BASE_URL
        self.timeout = settings.PARALLEL_API_TIMEOUT_SECONDS

    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        if not self.api_key:
            raise ParallelError("Web research is not configured")

        try:
            response = requests.post(
                f"{self.base_url}{path}",
                headers={"x-api-key": self.api_key, "Content-Type": "application/json"},
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            data = response.json()
        except (requests.RequestException, ValueError) as exc:
            raise ParallelError("Web research is temporarily unavailable") from exc

        if not isinstance(data, dict):
            raise ParallelError("Web research returned an invalid response")
        return data

    def search(self, objective: str, search_queries: list[str] | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {"objective": objective}
        if search_queries:
            payload["search_queries"] = search_queries
        return self._post("/v1/search", payload)

    def extract(self, url: str, objective: str | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {"urls": [url]}
        if objective:
            payload["objective"] = objective
        return self._post("/v1/extract", payload)