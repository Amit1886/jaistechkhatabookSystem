from __future__ import annotations

from typing import Any


def normalize_search_response(data: dict[str, Any]) -> dict[str, Any]:
    sources = []
    for item in data.get("results") or []:
        if not isinstance(item, dict):
            continue
        url = item.get("url")
        if not url:
            continue
        sources.append(
            {
                "title": str(item.get("title") or url),
                "url": str(url),
                "excerpts": item.get("excerpts") or item.get("snippet") or [],
                "source_type": "Web Research",
            }
        )
    return {"sources": sources, "result_count": len(sources)}


def normalize_extract_response(data: dict[str, Any]) -> dict[str, Any]:
    results = []
    for item in data.get("results") or []:
        if not isinstance(item, dict):
            continue
        results.append(
            {
                "title": str(item.get("title") or item.get("url") or "Web page"),
                "url": str(item.get("url") or ""),
                "excerpts": item.get("excerpts") or [],
                "full_content": item.get("full_content") or "",
                "source_type": "Web Research",
            }
        )
    return {"results": results, "errors": data.get("errors") or []}