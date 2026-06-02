#!/usr/bin/env python3
"""Terminal live dashboard — polls /metrics in real time."""

from __future__ import annotations

import argparse
import time

import httpx


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--store-id", default="STORE_BLR_002")
    parser.add_argument("--api-url", default="http://localhost:8000")
    parser.add_argument("--interval", type=float, default=2.0)
    args = parser.parse_args()

    print("Store Intelligence Live Dashboard (Ctrl+C to stop)")
    while True:
        try:
            with httpx.Client(timeout=10.0) as client:
                metrics = client.get(f"{args.api_url}/stores/{args.store_id}/metrics").json()
                anomalies = client.get(f"{args.api_url}/stores/{args.store_id}/anomalies").json()
            print(
                f"\rVisitors: {metrics['unique_visitors']:>4} | "
                f"Conversion: {metrics['conversion_rate'] * 100:5.1f}% | "
                f"Queue: {metrics['queue_depth']:>2} | "
                f"Anomalies: {len(anomalies['anomalies']):>2}",
                end="",
                flush=True,
            )
        except Exception as exc:
            print(f"\rWaiting for API... ({exc})", end="", flush=True)
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
