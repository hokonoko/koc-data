"""Step 1: extract the KOC subset from gmmtea/owarai-data seed CSVs."""
from __future__ import annotations

import csv
import io
from datetime import datetime, timezone

from common import DATA, ensure_dirs, get, log, write_json

BASE = "https://raw.githubusercontent.com/gmmtea/owarai-data/main/seed_csv"
FILES = [
    "editions.csv",
    "final_results.csv",
    "judge_scores.csv",
    "edition_judges.csv",
    "judges.csv",
]


def main() -> None:
    ensure_dirs()
    sources = {"fetched_at": datetime.now(timezone.utc).isoformat(), "base": BASE, "files": {}}
    for name in FILES:
        text = get(f"{BASE}/{name}").text
        rows = list(csv.DictReader(io.StringIO(text)))
        fields = list(rows[0].keys()) if rows else []
        koc = [r for r in rows if r.get("comp") == "koc"] if "comp" in fields else rows
        out = DATA / name
        with out.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else [], extrasaction="ignore")
            w.writeheader()
            w.writerows(koc)
        sources["files"][name] = {"rows": len(rows), "koc_rows": len(koc)}
        log(f"{name}: {len(koc)} KOC rows (of {len(rows)}) -> {out.name}")
    write_json(DATA / "sources_owarai.json", sources)


if __name__ == "__main__":
    main()
