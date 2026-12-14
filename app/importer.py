"""CLI tool to transform HarborFlow CSV orders and JSONL events and post them to the HTTP API."""
from __future__ import annotations

import argparse
import json
import urllib.request
from pathlib import Path

from app.service import load_events_jsonl, load_orders_csv

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def _post_json(url: str, payload: dict) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.load(resp)


def main() -> int:
    parser = argparse.ArgumentParser(description="HarborFlow HF-V1 CSV/JSONL batch importer")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="Running HarborFlow API URL")
    parser.add_argument("--orders", type=Path, default=DATA_DIR / "harborflow_orders.csv")
    parser.add_argument("--events", type=Path, default=DATA_DIR / "carrier_events.jsonl")
    args = parser.parse_args()

    orders_res = _post_json(f"{args.base_url}/api/v1/import/orders", {"orders": load_orders_csv(args.orders)})
    events_res = _post_json(f"{args.base_url}/api/v1/import/events", {"events": load_events_jsonl(args.events)})
    print(json.dumps({"orders": orders_res, "events": events_res}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
