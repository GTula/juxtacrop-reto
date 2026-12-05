import json
from functools import lru_cache
from pathlib import Path

CATALOG_PATH = Path(__file__).resolve().parents[2] / "config" / "cultivos.json"


@lru_cache
def load_catalog() -> dict:
    return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))


def crop_ids() -> set[str]:
    return {crop["id"] for crop in load_catalog()["crops"]}
