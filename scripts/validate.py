"""Validate generated datasets and write COVERAGE.md."""
from __future__ import annotations

import csv
import json
from collections import Counter

from common import DATA, log

FIELDS = ["editions.csv", "final_results.csv", "judge_scores.csv", "edition_judges.csv", "offices.csv"]


def read(name: str) -> list[dict]:
    with (DATA / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main() -> None:
    lines = ["# KOC データ カバレッジ", "", "自動生成: scripts/validate.py", ""]
    for name in FIELDS:
        rows = read(name)
        years = sorted({r.get("year", "") for r in rows if r.get("year")})
        lines.append(f"- {name}: {len(rows)} 行 / 年: {years[0] if years else '-'}-{years[-1] if years else '-'}")
        log(f"{name}: {len(rows)} rows")

    for p in sorted((DATA / "rounds").glob("*.json")):
        j = json.loads(p.read_text(encoding="utf-8"))
        by = Counter(s["round"] for s in j["sessions"])
        ent = sum(len(s["entrants"]) for s in j["sessions"])
        pas = sum(len(s["passed"]) for s in j["sessions"])
        lines.append(f"- rounds/{p.stem}.json: セッション {len(j['sessions'])} / 出場者 {ent} / 合格者 {pas} / " +
                     ", ".join(f"{k}={v}" for k, v in sorted(by.items())))

    offices = read("offices.csv")
    finals = read("final_results.csv")
    final_teams = {r["comedian_name"] for r in finals if r.get("rank") not in ("準決勝進出", "決勝進出", "")}
    office_teams = {r["team"] for r in offices}
    matched = final_teams & office_teams
    lines += [
        "",
        f"決勝進出チーム {len(final_teams)} 組のうち、事務所マスタに存在するチーム: {len(matched)} 組 "
        f"({len(matched) / max(len(final_teams), 1):.0%})",
        "",
        "注: 1回戦の出場者は公式アーカイブの表記に依存するため、表記ゆれによる取りこぼしがあります。",
    ]
    out = DATA / "COVERAGE.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    log("wrote", out)


if __name__ == "__main__":
    main()
