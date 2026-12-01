"""Re-apply round inference to already-crawled round JSON files."""
from __future__ import annotations

import json

from common import DATA, log
from crawl_archive import infer_round


def main() -> None:
    for p in sorted((DATA / "rounds").glob("*.json")):
        j = json.loads(p.read_text(encoding="utf-8"))
        changed = 0
        for s in j.get("sessions", []):
            new = infer_round(s.get("title", "") + " " + s.get("url", ""))
            if new != s.get("round"):
                s["round"] = new
                changed += 1
        p.write_text(json.dumps(j, ensure_ascii=False, indent=2), encoding="utf-8")
        log(f"{p.name}: relabelled {changed} sessions")


if __name__ == "__main__":
    main()
