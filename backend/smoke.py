"""End-to-end smoke check against the real app (no pytest needed)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

SESSION = "smoketest0123456789"
HEADERS = {"X-Session-Id": SESSION}


def main() -> None:
    with TestClient(app) as client:
        print("health:", client.get("/api/health").json())
        cfg = client.get("/api/config").json()
        print("provider:", cfg["provider"])
        print("tools:", len(cfg["tools"]))

        demo = client.post("/api/datasets/demo", headers=HEADERS).json()
        ds = demo["dataset"]
        print("demo dataset:", ds)

        res = client.post(
            "/api/agent/run",
            headers=HEADERS,
            json={"request": "Analyze business performance: which products perform best, how did revenue trend over time, and are there unusual orders?", "dataset_id": ds["id"]},
        )
        print("status code:", res.status_code)
        data = res.json()
        if res.status_code != 200:
            print(json.dumps(data, indent=2)[:3000])
            return
        print("\nANSWER:\n", data["answer"][:1200])
        print("\nPLAN:", [s["tool"] for s in data["plan"]])
        print("TOOL CALLS:")
        for t in data["tool_calls"]:
            print(f"  - {t['tool']}: {t['status']} ({t['duration_ms']}ms) {str(t['summary'])[:120]}")
        print("charts:", len(data["charts"]))
        print("findings:", len(data["findings"]), "limitations:", data["limitations"][:2])
        print("critique:", data["critique"])
        print("followups:", data["followups"])
        print("provider:", data["provider"], data["provider_mode"], "duration:", data["duration_ms"])

        rep = client.get("/api/reports", headers=HEADERS).json()
        print("\nreports:", rep)
        if rep["reports"]:
            rid = rep["reports"][0]["id"]
            r = client.get(f"/api/reports/{rid}/download?format=html", headers=HEADERS)
            print("report html bytes:", len(r.content))


if __name__ == "__main__":
    main()
