"""Discover old KOC pages in Common Crawl and optionally fetch WARC records."""
from __future__ import annotations

import argparse
import gzip
import json
import re
import time

import requests
from bs4 import BeautifulSoup

from common import DATA, ensure_dirs, log, write_json
from crawl_wayback import parse_snapshot

INDEXES = [
    "CC-MAIN-2024-30", "CC-MAIN-2022-49", "CC-MAIN-2021-49", "CC-MAIN-2020-50",
    "CC-MAIN-2019-51", "CC-MAIN-2018-43", "CC-MAIN-2017-51", "CC-MAIN-2016-44",
    "CC-MAIN-2015-52", "CC-MAIN-2014-41", "CC-MAIN-2013-48",
]
BASE = "https://index.commoncrawl.org/{}-index"


def discover(year: int) -> list[dict]:
    found: dict[str, dict] = {}
    for cid in INDEXES:
        url = BASE.format(cid)
        for pat in [f"*.king-of-conte.com/{year}/*", f"*.king-of-conte.com/blog/{year}/*"]:
            try:
                r = requests.get(url, params={"url": pat, "output": "json"}, timeout=60)
            except Exception:  # noqa: BLE001
                continue
            if r.status_code != 200:
                continue
            for line in r.text.splitlines():
                if not line.startswith("{"):
                    continue
                try:
                    x = json.loads(line)
                except Exception:  # noqa: BLE001
                    continue
                u = x.get("url", "")
                low = u.lower()
                if x.get("status") != "200" or "text/html" not in x.get("mime", ""):
                    continue
                if f"/{year}/" not in u and f"blog/{year}/" not in u and f"/{year}_schedule/" not in u:
                    continue
                if not any(k in low for k in ["schedule", "result", "report"]):
                    continue
                if any(x in low for x in [".gif", ".jpg", ".png", ".css", ".js"]):
                    continue
                if u not in found:
                    x["index"] = cid
                    found[u] = x
        log(f"{year} {cid}: cumulative {len(found)} captures")
    return list(found.values())


def fetch_record(rec: dict) -> str:
    start = int(rec["offset"])
    end = start + int(rec["length"]) - 1
    headers = {"Range": f"bytes={start}-{end}", "User-Agent": "KOCDataResearch/1.0"}
    r = requests.get(f"https://data.commoncrawl.org/{rec['filename']}", headers=headers, timeout=90)
    r.raise_for_status()
    raw = r.content
    try:
        raw = gzip.decompress(raw)
    except Exception:  # noqa: BLE001
        pass
    # WARC record -> HTTP headers -> HTML payload
    text = raw.decode("utf-8", errors="replace")
    parts = re.split(r"\r?\n\r?\n", text, maxsplit=2)
    return parts[-1] if parts else text


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", nargs="*", type=int, default=list(range(2008, 2015)))
    ap.add_argument("--fetch", type=int, default=0, help="fetch up to N records per year")
    ap.add_argument("--reuse-index", action="store_true", help="reuse commoncrawl_index.json")
    args = ap.parse_args()
    ensure_dirs()
    index: dict[str, list[dict]] = {}
    index_path = DATA / "commoncrawl_index.json"
    if args.reuse_index and index_path.exists():
        index = json.loads(index_path.read_text(encoding="utf-8"))
    for year in args.years:
        recs = index.get(str(year)) if args.reuse_index else discover(year)
        if recs is None:
            recs = discover(year)
        index[str(year)] = recs
        log(f"{year}: {len(recs)} Common Crawl captures")
        if args.fetch and recs:
            path = DATA / "rounds" / f"{year}.json"
            data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {
                "year": year, "source_base": "", "crawled_at": "", "candidate_pages": 0, "sessions": []
            }
            added = 0
            for rec in recs[:args.fetch]:
                try:
                    html = fetch_record(rec)
                    item = parse_snapshot(BeautifulSoup(html, "html.parser"), rec["url"], year)
                    if item:
                        item["parse_mode"] = "commoncrawl"
                        item["snapshot_timestamp"] = rec.get("timestamp")
                        data["sessions"].append(item)
                        added += 1
                except Exception as exc:  # noqa: BLE001
                    log(f"  fetch fail {rec['url']}: {exc}")
                time.sleep(1)
            path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            log(f"{year}: fetched {added} sessions")
    write_json(DATA / "commoncrawl_index.json", index)


if __name__ == "__main__":
    main()
