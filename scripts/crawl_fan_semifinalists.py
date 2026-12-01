"""Scrape 2008-2011 KOC semifinalist matrix from takomusuko fan page."""
from __future__ import annotations

import json
import unicodedata

import requests
from bs4 import BeautifulSoup

from common import DATA, ensure_dirs, log, write_csv

URL = "http://www.takomusuko.com/king-of-conte.htm"
YEARS = [2008, 2009, 2010, 2011]


def norm(s: str) -> str:
    return unicodedata.normalize("NFKC", s).strip()


def main() -> None:
    ensure_dirs()
    soup = BeautifulSoup(requests.get(URL, timeout=40).content, "html.parser")
    table = None
    for t in soup.find_all("table"):
        if "コンビ名" in t.get_text(" ", strip=True) and "予想" in t.get_text(" ", strip=True):
            table = t
            break
    if table is None:
        log("semifinalist table not found")
        return
    rows: list[dict] = []
    for tr in table.find_all("tr"):
        cells = [norm(c.get_text(" ", strip=True)) for c in tr.find_all(["th", "td"], recursive=False)]
        for side in (0, 8):
            chunk = cells[side:side + 8]
            if len(chunk) < 7 or chunk[0] in ("コンビ名", ""):
                continue
            name = chunk[0]
            office = chunk[1]
            for i, code in enumerate(chunk[3:7]):
                if code in ("準", "決"):
                    rows.append({"year": str(YEARS[i]), "team": name,
                                 "office_raw": office, "result_code": code})
    rows = list({(r["year"], r["team"]): r for r in rows}.values())
    rows.sort(key=lambda r: (r["year"], r["team"]))
    write_csv(DATA / "fan_semifinalists.csv", rows, ["year", "team", "office_raw", "result_code"])
    log(f"fan_semifinalists.csv: {len(rows)} rows")

    for year in YEARS:
        names = sorted({r["team"] for r in rows if r["year"] == str(year)})
        if not names:
            continue
        path = DATA / "rounds" / f"{year}.json"
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {
            "year": year, "source_base": "", "crawled_at": "", "candidate_pages": 0, "sessions": []
        }
        data["sessions"] = [s for s in data["sessions"] if s.get("parse_mode") != "fan_semifinal"]
        data["sessions"].append({
            "url": URL, "title": "準決勝進出者一覧（タコムスコ）", "round": "semifinal",
            "date": "", "venue": "", "groups": [], "entrants": [], "passed": names,
            "parse_mode": "fan_semifinal",
        })
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        log(f"{year}: fan semifinalists {len(names)} teams")


if __name__ == "__main__":
    main()
