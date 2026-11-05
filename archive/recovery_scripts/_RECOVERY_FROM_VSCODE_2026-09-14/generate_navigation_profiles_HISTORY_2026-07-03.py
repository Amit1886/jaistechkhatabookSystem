#!/usr/bin/env python3
"""Generate simple navigation profiles from keyboard_inventory.json

Each profile lists focusable snippets in document order for a template.
Writes `navigation_profiles.json` at repo root.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    inv_path = ROOT / "keyboard_inventory.json"
    if not inv_path.exists():
        print("keyboard_inventory.json not found. Run scripts/generate_keyboard_inventory.py first.")
        return
    data = json.loads(inv_path.read_text(encoding="utf-8"))
    profiles = {}
    for s in data.get("screens", []):
        tpl = s.get("template")
        items = s.get("items_sample", [])
        seq = [f"L{it['line']}: {it['snippet'][:100]}" for it in items]
        profiles[tpl] = {"focusable_count": s.get("focusable_count", 0), "sequence": seq}

    out_path = ROOT / "navigation_profiles.json"
    out_path.write_text(json.dumps({"generated_at": __import__('datetime').datetime.utcnow().isoformat()+"Z", "profiles": profiles}, indent=2))
    print("Written:", out_path)


if __name__ == "__main__":
    main()
