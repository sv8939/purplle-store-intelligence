#!/usr/bin/env python3
"""Transform Brigade POS CSV into challenge pos_transactions.csv format."""

from __future__ import annotations

import csv
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
from pathlib import Path

SOURCE = Path("data/Brigade_Bangalore_10_April_26 (1)bc6219c.csv")
OUTPUT = ROOT / "data" / "pos_transactions.csv"
STORE_ID = "STORE_BLR_002"
IST = ZoneInfo("Asia/Kolkata")


def parse_timestamp(date_str: str, time_str: str) -> str:
    dt = datetime.strptime(f"{date_str} {time_str}", "%d-%m-%Y %H:%M:%S").replace(tzinfo=IST)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main() -> None:
    if not SOURCE.exists():
        raise FileNotFoundError(f"POS source not found: {SOURCE}")

    orders: dict[str, dict] = defaultdict(lambda: {"total": 0.0, "date": "", "time": ""})
    with SOURCE.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            oid = row["order_id"]
            orders[oid]["date"] = row["order_date"]
            orders[oid]["time"] = row["order_time"]
            orders[oid]["total"] += float(row["total_amount"] or 0)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["store_id", "transaction_id", "timestamp", "basket_value_inr"])
        for idx, (order_id, data) in enumerate(
            sorted(orders.items(), key=lambda item: (item[1]["date"], item[1]["time"])),
            start=1,
        ):
            writer.writerow(
                [
                    STORE_ID,
                    f"TXN_{idx:05d}",
                    parse_timestamp(data["date"], data["time"]),
                    f"{data['total']:.2f}",
                ]
            )

    print(f"Wrote {len(orders)} transactions to {OUTPUT}")


if __name__ == "__main__":
    main()
