"""Recover 2008-2014 KOC entry lists from Internet Archive snapshots."""
from __future__ import annotations

import argparse
import json
import re
import time

import requests
from bs4 import BeautifulSoup

from common import DATA, ensure_dirs, log
from crawl_archive import clean_lines, infer_round

CDX = "http://web.archive.org/cdx/search/cdx"
SNAP = "http://web.archive.org/web/{ts}id_/{orig}"
UA = "KOCDataResearch/1.0 (non-commercial historical dataset; local build)"

PATTERNS = {
    2008: ["king-of-conte.com/2008/*"],
    2009: ["king-of-conte.com/2009/*"],
    2010: ["king-of-conte.com/2010_schedule/*", "king-of-conte.com/2010/*"],
    2011: ["king-of-conte.com/blog/2011/*"],
    2012: ["king-of-conte.com/blog/2012/*"],
    2013: ["king-of-conte.com/2013/*"],
    2014: ["king-of-conte.com/blog/2014/*"],
}


def snapshot_urls(year: int, limit: int = 80) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for pat in PATTERNS[year]:
        params = {
            "url": pat, "output": "json", "filter": "statuscode:200",
            "filter": "mimetype:text/html", "fl": "timestamp,original",
            "collapse": "urlkey", "limit": str(limit),
        }
        try:
            r = requests.get(CDX, params=params, headers={"User-Agent": UA}, timeout=60)
        except Exception as exc:  # noqa: BLE001
            log(f"  CDX error {pat}: {exc}")
            continue
        if r.status_code != 200 or not r.text.startswith("["):
            log(f"  CDX failed {pat}: {r.status_code}")
            continue
        rows = r.json()[1:]
        for ts, orig in rows:
            o = orig.replace(":80", "")
            low = o.lower()
            if not any(k in low for k in ["schedule", "result", "report"]):
                continue
            if any(x in low for x in [".gif", ".jpg", ".png", ".css", ".js"]):
                continue
            if "/m/" in low or "/common/" in low:
                continue
            out.append((ts, o))
    return list(dict.fromkeys(out))


def parse_snapshot(soup: BeautifulSoup, url: str, year: int) -> dict | None:
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    body = soup.select_one(".entry-content") or soup.select_one(".entry-body") or soup.select_one("article")
    text = body.get_text("\n", strip=True) if body else soup.get_text("\n", strip=True)
    lines = clean_lines(text)
    # drop navigation / footer noise
    noise = ["PAGE TOP", "キングオブコント", "携帯サイト", "商品番号", "ホーム", "アーカイブ",
             "お問い合わせ", "投稿時刻", "コメント", "schedule", "schedul", "月)", "日)", "(月)", "(火)"]
    lines = [s for s in lines if not any(n in s for n in noise) and len(s) <= 32]
    # keep only the part after an 出場者 heading when present
    for i, s in enumerate(lines):
        if "出場者" in s or "通過者" in s or "合格者" in s:
            lines = lines[i + 1:]
            break
    if len(set(lines)) < 8:
        return None
    rnd = infer_round(title + " " + text + " " + url)
    return {
        "url": url, "original_url": url.split("/id_/")[-1],
        "title": title, "round": rnd, "date": "", "venue": "",
        "groups": [{"part": "", "group": "", "names": lines}],
        "entrants": lines, "passed": [], "parse_mode": "wayback",
    }


def crawl_year(year: int, delay: float) -> dict:
    snaps = snapshot_urls(year)
    log(f"{year}: {len(snaps)} Wayback snapshots")
    path = DATA / "rounds" / f"{year}.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {
        "year": year, "source_base": "", "crawled_at": "", "candidate_pages": 0, "sessions": []
    }
    known = {s["url"] for s in data["sessions"]}
    added = 0
    for i, (ts, orig) in enumerate(snaps):
        url = SNAP.format(ts=ts, orig=orig)
        if url in known:
            continue
        time.sleep(delay)
        try:
            r = requests.get(url, headers={"User-Agent": UA}, timeout=60)
            if r.status_code != 200:
                continue
        except Exception:  # noqa: BLE001
            continue
        item = parse_snapshot(BeautifulSoup(r.content, "html.parser"), url, year)
        if item:
            data["sessions"].append(item)
            known.add(url)
            added += 1
        if (i + 1) % 10 == 0:
            log(f"  {i + 1}/{len(snaps)} checked, +{added} sessions")
    data["wayback_recovered"] = added
    data["crawled_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    log(f"{year}: recovered {added} sessions")
    return data


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", nargs="*", type=int, default=list(range(2008, 2015)))
    ap.add_argument("--delay", type=float, default=1.0)
    args = ap.parse_args()
    ensure_dirs()
    for y in args.years:
        crawl_year(y, args.delay)


if __name__ == "__main__":
    main()
