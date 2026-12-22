"""Manual opt-in integration exercise. No input files, messages or credentials."""
import json
import os
from pathlib import Path

from verification.engine import collect

if __name__ == "__main__":
    if os.environ.get("JOBSHIELD_ONLINE") != "1":
        raise SystemExit("Enable JOBSHIELD_ONLINE for this public metadata test.")
    items = collect("Cloudflare", "example.com", {"title":"Software Engineer"}, "", True)
    Path("evaluation/live_check.json").write_text(json.dumps(items, indent=2), encoding="utf8")
    for item in items:
        print(item["source"], item["status"], item["reason"])