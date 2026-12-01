"""Step 3: build a team -> office master from several sources."""
from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from bs4 import BeautifulSoup

from common import DATA, ensure_dirs, get, log, write_csv, write_json

WIKI = "https://ja.wikipedia.org/wiki/%E3%82%AD%E3%83%B3%E3%82%B0%E3%82%AA%E3%83%96%E3%82%B3%E3%83%B3%E3%83%88"
M1_BASE = "https://raw.githubusercontent.com/satory074/m1-omoroi/main/data/combi"
KEYS = [
    "よしもと", "吉本", "プロダクション", "SMA", "松竹", "ワタナベ", "ホリプロ",
    "サンミュージック", "マセキ", "タイタン", "浅井", "グレープ", "ケイダッシュ",
    "ASH&D", "フラットファイヴ", "NEET", "太田", "フリー", "無所属", "ザ・森東",
    "トゥインクル", "ホリプロコム", "アマチュア",
]
CANON = {
    "よしもとクリエイティブ・エージェンシー": "吉本興業",
    "吉本興業": "吉本興業",
    "SMA NEET Project": "SMA",
    "SMA": "SMA",
    "プロダクション人力舎": "プロダクション人力舎",
    "フラットファイヴ": "フラットファイヴ",
    "フリー": "フリー",
    "無所属": "フリー",
}


def normalize(raw: str) -> str:
    s = raw.strip()
    if s.startswith("プロ（") and s.endswith("）"):
        s = s[3:-1]
    s = s.split("/")[0].strip()
    s = re.sub(r"[（(].*?[)）]", "", s).strip()
    s = s.strip("（）() ")
    return CANON.get(s, s)


def wikipedia_finalists() -> list[dict]:
    soup = BeautifulSoup(get(WIKI).content, "html.parser")
    rows: list[dict] = []
    for t in soup.find_all("table"):
        head = " ".join(th.get_text(" ", strip=True) for th in t.find_all("th")[:5])
        if "グループ名" not in head or "所属事務所" not in head:
            continue
        h = t.find_previous(["h2", "h3", "h4"])
        ht = h.get_text(" ", strip=True) if h else ""
        m = re.search(r"(20\d{2})", ht)
        if not m:
            continue
        year = int(m.group(1))
        for tr in t.find_all("tr"):
            for c in tr.find_all(["th", "td"], recursive=False):
                cc = BeautifulSoup(str(c), "html.parser")
                for x in cc.select(".reference, sup"):
                    x.decompose()
                parts = [p.strip() for p in cc.get_text(" | ", strip=True).split(" | ") if p.strip()]
                hit = -1
                for i, part in enumerate(parts):
                    if any(k in part for k in KEYS):
                        hit = i
                        break
                if hit <= 0:
                    continue
                team = re.sub(r"\[.*?\]", "", parts[hit - 1]).strip()
                office = re.sub(r"\[.*?\]", "", parts[hit]).strip()
                if not team or len(team) > 30:
                    continue
                rows.append({
                    "team": team, "year": str(year), "office_raw": office,
                    "office_normalized": normalize(office),
                    "source": "wikipedia_koc_final", "confidence": "high",
                    "years": str(year), "note": "出場当時の所属",
                })
                break
    return rows


def m1_combi_offices() -> list[dict]:
    def load(n: int) -> list[dict]:
        try:
            data = json.loads(get(f"{M1_BASE}/{n}.json", tries=2).text)
        except Exception:  # noqa: BLE001
            return []
        out = []
        for cid, c in data.items():
            belong = (c.get("belong") or "").strip()
            name = (c.get("name") or "").strip()
            if not belong or not name:
                continue
            years = sorted((c.get("history") or {}).keys())
            out.append({
                "team": name, "year": "", "office_raw": belong,
                "office_normalized": normalize(belong),
                "source": "m1_omoroi_combi", "confidence": "medium",
                "years": ",".join(years), "note": "belong is one value per combi, not year-specific",
            })
        return out

    with ThreadPoolExecutor(max_workers=8) as ex:
        shards = list(ex.map(load, range(102)))
    return [r for shard in shards for r in shard]


def archive_annotations() -> list[dict]:
    rows = []
    for path in sorted((DATA / "rounds").glob("*.json")):
        try:
            j = json.loads(path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        year = str(j.get("year", ""))
        for s in j.get("sessions", []):
            for name in (s.get("entrants") or []) + (s.get("passed") or []):
                m = re.search(r"[（(]([^（）()]{2,30})[）)]\s*$", name)
                if not m:
                    continue
                office = m.group(1)
                if not any(k in office for k in KEYS):
                    continue
                team = re.sub(r"[（(][^（）()]*[）)]\s*$", "", name).strip()
                rows.append({
                    "team": team, "year": year, "office_raw": office,
                    "office_normalized": normalize(office),
                    "source": "koc_archive_annotation", "confidence": "medium",
                    "years": year, "note": "office written in parenthesis on official entry list",
                })
    return rows


def fan_offices() -> list[dict]:
    import csv
    path = DATA / "fan_semifinalists.csv"
    if not path.exists():
        return []
    out = []
    with path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            office = r.get("office_raw", "")
            out.append({
                "team": r["team"], "year": r["year"], "office_raw": office,
                "office_normalized": normalize(office),
                "source": "fan_takomusuko_semifinal", "confidence": "medium",
                "years": r["year"], "note": "abbreviated office label on fan page",
            })
    return out


def main() -> None:
    ensure_dirs()
    rows = wikipedia_finalists() + archive_annotations() + m1_combi_offices() + fan_offices()
    # de-duplicate by (team, year, office_raw, source)
    seen = set()
    uniq = []
    for r in rows:
        key = (r["team"], r["year"], r["office_raw"], r["source"])
        if key in seen:
            continue
        seen.add(key)
        uniq.append(r)
    fields = ["team", "year", "office_raw", "office_normalized", "source", "confidence", "years", "note"]
    write_csv(DATA / "offices.csv", uniq, fields)
    master: dict[str, list[dict]] = {}
    for r in uniq:
        master.setdefault(r["team"], []).append({
            "office_raw": r["office_raw"], "office_normalized": r["office_normalized"],
            "year": r["year"], "source": r["source"], "confidence": r["confidence"],
        })
    write_json(DATA / "office_master.json", {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "sources": [WIKI, M1_BASE, f"{DATA.parent.parent.name}/data/koc/rounds"],
        "teams": master,
    })
    from collections import Counter
    log("offices.csv rows:", len(uniq), "unique teams:", len(master))
    log("by source:", dict(Counter(r["source"] for r in uniq)))


if __name__ == "__main__":
    main()
