"""Wayback recovery using a real browser (Playwright), useful when requests are blocked."""
from __future__ import annotations

import argparse
import json
import time

from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

from common import DATA, ensure_dirs, log
from crawl_wayback import parse_snapshot

CDX = "http://web.archive.org/cdx/search/cdx"


def discover(page, year: int, limit: int) -> list[tuple[str, str]]:
    patterns = [f"king-of-conte.com/{year}/*", f"king-of-conte.com/blog/{year}/*"]
    if year == 2010:
        patterns.insert(0, "king-of-conte.com/2010_schedule/*")
    out: list[tuple[str, str]] = []
    for pat in patterns:
        url = (f"{CDX}?url={pat.replace('*', '%2A')}&output=json&filter=statuscode:200"
               f"&filter=mimetype:text/html&fl=timestamp,original&collapse=urlkey&limit={limit}")
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            text = page.inner_text("body")
            rows = json.loads(text)[1:]
        except Exception as exc:  # noqa: BLE001
            log(f"  CDX failed {pat}: {exc}")
            continue
        for ts, orig in rows:
            o = orig.replace(":80", "")
            low = o.lower()
            if not any(k in low for k in ["schedule", "result", "report"]):
                continue
            if any(x in low for x in [".gif", ".jpg", ".png", ".css", ".js"]):
                continue
            out.append((ts, o))
    return list(dict.fromkeys(out))


def crawl_year(page, year: int, delay: float, limit: int) -> None:
    snaps = discover(page, year, limit)
    log(f"{year}: {len(snaps)} browser Wayback snapshots")
    path = DATA / "rounds" / f"{year}.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {
        "year": year, "source_base": "", "crawled_at": "", "candidate_pages": 0, "sessions": []
    }
    known = {s["url"] for s in data["sessions"]}
    added = 0
    for i, (ts, orig) in enumerate(snaps):
        url = f"http://web.archive.org/web/{ts}id_/{orig}"
        if url in known:
            continue
        time.sleep(delay)
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            html = page.content()
        except Exception as exc:  # noqa: BLE001
            log(f"  navigate fail {url}: {exc}")
            continue
        item = parse_snapshot(BeautifulSoup(html, "html.parser"), url, year)
        if item:
            item["parse_mode"] = "wayback_browser"
            data["sessions"].append(item)
            known.add(url)
            added += 1
        if (i + 1) % 10 == 0:
            log(f"  {i + 1}/{len(snaps)} checked, +{added} sessions")
    data["wayback_browser_recovered"] = added
    data["crawled_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    log(f"{year}: browser recovered {added} sessions")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", nargs="*", type=int, default=list(range(2008, 2015)))
    ap.add_argument("--delay", type=float, default=2.0)
    ap.add_argument("--limit", type=int, default=40)
    args = ap.parse_args()
    ensure_dirs()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page()
        for year in args.years:
            crawl_year(page, year, args.delay, args.limit)
        browser.close()


if __name__ == "__main__":
    main()
