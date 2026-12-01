from __future__ import annotations

import csv
import json
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "koc"
RAW = ROOT / "raw"

UA = "KOCDataResearch/1.0 (non-commercial historical dataset; local build)"


def ensure_dirs() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    RAW.mkdir(parents=True, exist_ok=True)


def get(url: str, *, tries: int = 3, delay: float = 0.3) -> requests.Response:
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, headers={"User-Agent": UA}, timeout=40)
            if r.status_code == 200:
                return r
            last = RuntimeError(f"HTTP {r.status_code} for {url}")
        except Exception as exc:  # noqa: BLE001
            last = exc
        if i < tries - 1:
            time.sleep(delay * (i + 1))
    raise last  # type: ignore[misc]


def soup_of(url: str, **kw) -> BeautifulSoup:
    return BeautifulSoup(get(url, **kw).content, "html.parser")


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def log(*args) -> None:
    print(*args, flush=True)
