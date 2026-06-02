"""Store layout loading and ID resolution."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAYOUT_PATH = ROOT / "data" / "store_layout.json"


@lru_cache(maxsize=1)
def load_layout() -> dict:
    with LAYOUT_PATH.open(encoding="utf-8") as handle:
        return json.load(handle)


def resolve_store_id(store_id: str) -> str:
    for store in load_layout()["stores"]:
        if store_id in {store["store_id"], *store.get("aliases", [])}:
            return store["store_id"]
    return store_id


def get_store(store_id: str) -> dict | None:
    canonical = resolve_store_id(store_id)
    for store in load_layout()["stores"]:
        if store["store_id"] == canonical:
            return store
    return None


def all_store_ids() -> list[str]:
    return [store["store_id"] for store in load_layout()["stores"]]
