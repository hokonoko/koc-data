"""Step 2: crawl KOC official archive for round-by-round entrants / passers.

Usage:
  python scripts/crawl_archive.py                 # all years 2008-2026
  python scripts/crawl_archive.py --years 2025 2024
"""
from __future__ import annotations

import argparse
import re
import time
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from common import DATA, ensure_dirs, get, log, write_json

BASE = "https://archive.king-of-conte.com"
NOTE_PATTERNS = [
    r"出番順ではありません", r"集合", r"開場", r"開演", r"チケット", r"集合時間",
    r"受付", r"お越し", r"ご迷惑", r"禁止", r"スタッフ", r"注意", r"五十音順",
    r"以上", r"当日券", r"販売", r"予告", r"天候", r"変更", r"中止", r"⇒", r">>",
]


def clean_lines(text: str, *, allow_parens: bool = True) -> list[str]:
    out: list[str] = []
    for raw in re.split(r"\r?\n", text):
        s = raw.strip().strip("\u3000").strip()
        if not s:
            continue
        if any(re.search(p, s) for p in NOTE_PATTERNS):
            continue
        if s in {"・", "-", "—"}:
            continue
        if not allow_parens and (s.startswith("（") or s.startswith("(")):
            continue
        out.append(s)
    # de-duplicate while preserving order
    seen: set[str] = set()
    uniq = []
    for s in out:
        if s not in seen:
            seen.add(s)
            uniq.append(s)
    return uniq


def infer_round(text: str) -> str:
    t = text.replace(" ", "")
    u = t.lower()
    if "準決勝" in t or re.search(r"sf\d|semi[-_]?final|準決", u):
        return "semifinal"
    if "準々決勝" in t or re.search(r"qf\d|quater|準々", u):
        return "quarterfinal"
    if "決勝" in t or "finalist" in u or re.search(r"/final", u):
        return "final"
    if "3回戦" in t or "三次予選" in t or re.search(r"y0?3[-/]?\d*", u):
        return "third"
    if "2回戦" in t or "2次予選" in t or "二次予選" in t or re.search(r"y0?2[-/]?\d*|2nd|second", u):
        return "second"
    if "1回戦" in t or "1次予選" in t or "一次予選" in t or re.search(r"y0?1[-/]?\d*|yosen01", u):
        return "first"
    return "unknown"


def infer_date_venue(title: str) -> tuple[str, str]:
    m = re.search(r"(\d{1,2}月\d{1,2}日)", title)
    date = m.group(1) if m else ""
    venue = ""
    m = re.search(r"[（\[]([^）\]]{2,30})[）\]]", title)
    if m:
        venue = m.group(1)
    return date, venue



def parse_group_text(text: str) -> list[dict]:
    groups: list[dict] = []
    current = {"part": "", "group": "", "names": []}
    seen_names: set[str] = set()
    seen_groups: set[tuple[str, tuple[str, ...]]] = set()
    in_notes = False
    for line in re.split(r"\r?\n", text):
        s = line.strip().strip("\u3000").strip()
        if not s:
            continue
        if in_notes and not re.search(r"[＜<].{0,20}グループ", s):
            continue
        if "注意事項" in s:
            if current["names"]:
                key = (current["group"], tuple(current["names"]))
                if key not in seen_groups:
                    seen_groups.add(key)
                    groups.append(current)
            current = {"part": "", "group": "注意事項", "names": []}
            in_notes = True
            continue
        if re.search(r"[＜<].{0,20}グループ", s):
            in_notes = False
            if current["names"]:
                key = (current["group"], tuple(current["names"]))
                if key not in seen_groups:
                    seen_groups.add(key)
                    groups.append(current)
            current = {"part": "", "group": s.strip("＜＜<> "), "names": []}
            continue
        if any(re.search(p, s) for p in NOTE_PATTERNS):
            continue
        if s.startswith(("〇", "・", "URL", "http", "【", "（注", "※")):
            continue
        if len(s) > 32:
            continue
        if any(k in s for k in ["一般発売", "前売", "ご了承", "お願い", "台本", "音源", "楽曲", "CDデッキ", "wav", "mp3", "ファイル", "機種", "データ仕様", "再生", "持参", "使用", "変更", "可能性", "同時開催", "開場", "開演"]):
            continue
        if s in seen_names:
            continue
        seen_names.add(s)
        current["names"].append(s)
    if current["names"]:
        key = (current["group"], tuple(current["names"]))
        if key not in seen_groups:
            groups.append(current)
    return groups

def parse_modern(soup: BeautifulSoup, url: str) -> dict:
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    date, venue = infer_date_venue(title)
    groups: list[dict] = []
    ec = soup.select_one(".entry-content") or soup.select_one(".cast_list")
    if ec is not None:
        boxes = ec.select(".cast_list_box")
        if boxes:
            for box in boxes:
                h5 = box.find("h5")
                group = h5.get_text(" ", strip=True).split("集合")[0].strip() if h5 else ""
                names = []
                for ptag in box.find_all("p", recursive=False):
                    if "cast_list_order" in (ptag.get("class") or []):
                        continue
                    names.extend(clean_lines(ptag.get_text("\n", strip=True)))
                if names:
                    groups.append({"part": "", "group": group, "names": names})
        else:
            part = ""
            group = ""
            for el in ec.children:
                if not isinstance(el, Tag):
                    continue
                if el.name == "h4":
                    part = el.get_text(" ", strip=True)
                elif el.name == "h5":
                    group = el.get_text(" ", strip=True).split("-")[0].strip()
                elif el.name == "p" and "castlistOrder" not in (el.get("class") or []):
                    names = clean_lines(el.get_text("\n", strip=True))
                    if names:
                        groups.append({"part": part, "group": group, "names": names})
        if not groups:
            groups = parse_group_text(ec.get_text("\n", strip=True))
    passed = []
    pl = soup.select_one(".passList") or soup.select_one(".pass_list")
    if pl is not None:
        passed = clean_lines(pl.get_text("\n", strip=True))
    entrants = []
    for g in groups:
        entrants.extend(g["names"])
    return {
        "url": url, "title": title, "round": infer_round(title + " " + url),
        "date": date, "venue": venue, "groups": groups,
        "entrants": entrants, "passed": passed,
        "parse_mode": "modern",
    }


def parse_old_article(soup: BeautifulSoup, url: str) -> dict:
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    date, venue = infer_date_venue(title)
    body = soup.select_one(".entry-content") or soup.select_one(".asset-content") or soup.select_one("article")
    text = body.get_text("\n", strip=True) if body else ""
    groups = parse_group_text(text)
    entrants = [n for g in groups for n in g["names"]]
    is_pass = "合格" in title or "通過" in title or "結果" in title
    return {
        "url": url, "title": title, "round": infer_round(title + " " + url),
        "date": date, "venue": venue, "groups": groups if not is_pass else [],
        "entrants": [] if is_pass else entrants,
        "passed": entrants if is_pass else [],
        "parse_mode": "old_article",
    }


def parse_news_page(soup: BeautifulSoup, url: str) -> dict:
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    date, venue = infer_date_venue(title)
    body = soup.select_one(".entry-content") or soup.select_one(".pass_list") or soup.select_one("article")
    text = body.get_text("\n", strip=True) if body else ""
    names = clean_lines(text)
    return {
        "url": url, "title": title, "round": infer_round(title + " " + url),
        "date": date, "venue": venue, "groups": [], "entrants": [],
        "passed": names, "parse_mode": "news_passlist",
    }


def parse_2008_report(soup: BeautifulSoup, url: str) -> list[dict]:
    out = []
    for h in soup.find_all("h3", class_="subtit2"):
        title = h.get_text(" ", strip=True)
        div = h.find_next_sibling("div")
        if div is None:
            continue
        names = clean_lines(div.get_text("\n", strip=True))
        date, venue = infer_date_venue(title)
        out.append({
            "url": url + "#" + (h.get("id") or ""), "title": title,
            "round": infer_round(title), "date": date, "venue": venue,
            "groups": [], "entrants": [], "passed": names,
            "parse_mode": "old_report_2008",
        })
    return out


def internal_links(soup: BeautifulSoup, page_url: str, year: int) -> list[str]:
    links = []
    for a in soup.find_all("a", href=True):
        href = urljoin(page_url, a["href"]).split("#")[0].split("?")[0]
        if not href.startswith(BASE):
            continue
        if f"/{year}/" not in href:
            continue
        if BASE + f"/{year}/" == href.rstrip("/") + "/":
            continue
        if any(x in href for x in ["/entry/", "/about/", "/contact/"]):
            continue
        if href.endswith((".css", ".js", ".png", ".jpg")):
            continue
        links.append(href)
    return list(dict.fromkeys(links))


def candidate_urls(year: int) -> list[str]:
    base = f"{BASE}/{year}"
    if year >= 2022:
        idx = [f"{base}/schedule/"]
        pattern = re.compile(rf"/{year}/schedule/[A-Za-z0-9_.\-]+(?:/[A-Za-z0-9_.\-]+)*/?$")
    elif year == 2021:
        idx = [f"{base}/schedule.html", f"{base}/result.html"]
        pattern = re.compile(rf"/{year}/{year}/.+\.html?$")
    elif year in (2015, 2019):
        idx = [f"{base}/schedule/", f"{base}/result.html", f"{base}/result/"]
        if year == 2019:
            idx.insert(0, f"{base}/schedule/yosen1/")
        pattern = re.compile(rf"/{year}/{year}/.+\.html?$")
    elif year in (2016, 2017, 2018, 2020):
        idx = [f"{base}/schedule.html", f"{base}/result.html", f"{base}/result/"]
        pattern = re.compile(rf"/{year}/{year}/.+\.html?$")
    else:  # 2008-2014
        idx = [f"{base}/report/", f"{base}/report/index.html", f"{base}/schedule/"]
        pattern = re.compile(rf"/{year}/report/.+\.html?$")

    if year >= 2022:
        news_index = f"{BASE}/{year}/news/"
        found: list[str] = []
        for u in idx + [news_index]:
            try:
                soup = BeautifulSoup(get(u, tries=2).content, "html.parser")
            except Exception as exc:  # noqa: BLE001
                log(f"  index skip {u}: {exc}")
                continue
            links = [h for h in internal_links(soup, u, year) if pattern.search(h)]
            if u == news_index:
                links = [h for h in internal_links(soup, u, year)
                         if any(k in h.lower() for k in ["pass", "finalist", "semifinal", "2nd", "/qf", "/sf"])]
            found.extend(links)
        return list(dict.fromkeys(found))

    found: list[str] = []
    for u in idx:
        try:
            soup = BeautifulSoup(get(u, tries=2).content, "html.parser")
        except Exception as exc:  # noqa: BLE001
            log(f"  index skip {u}: {exc}")
            continue
        found.extend([h for h in internal_links(soup, u, year) if pattern.search(h)])
    return list(dict.fromkeys(found))


def crawl_year(year: int, delay: float, only_round: str | None) -> dict:
    urls = candidate_urls(year)
    log(f"{year}: {len(urls)} candidate pages")
    sessions = []
    for i, url in enumerate(urls):
        if delay:
            time.sleep(delay)
        try:
            soup = BeautifulSoup(get(url, tries=2).content, "html.parser")
        except Exception as exc:  # noqa: BLE001
            log(f"  fail {url}: {exc}")
            continue
        title = soup.title.get_text(" ", strip=True) if soup.title else ""
        if year >= 2022:
            keep = True
        else:
            keep = bool(
                re.search(r"/\d{4}/\d{4}/\d{2}/(?:y|ss)\d+", url)
                or any(k in title for k in ["出場者", "合格者", "通過者", "結果速報", "進出者"])
            )
        if not keep:
            continue
        if "/news/" in url and year >= 2022:
            items = [parse_news_page(soup, url)]
        elif year <= 2014 and "/report/" in url:
            items = parse_2008_report(soup, url)
        else:
            items = [parse_modern(soup, url)] if year >= 2022 else [parse_old_article(soup, url)]
        for item in items:
            if not item["entrants"] and not item["passed"]:
                continue
            if only_round and item["round"] != only_round:
                continue
            sessions.append(item)
        if (i + 1) % 10 == 0:
            log(f"  {i + 1}/{len(urls)} pages, {len(sessions)} sessions")
    result = {
        "year": year,
        "source_base": f"{BASE}/{year}/",
        "crawled_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "candidate_pages": len(urls),
        "sessions": sessions,
    }
    write_json(DATA / "rounds" / f"{year}.json", result)
    log(f"{year}: saved {len(sessions)} sessions -> rounds/{year}.json")
    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", nargs="*", type=int, default=list(range(2008, 2027)))
    ap.add_argument("--round", dest="only_round", default=None,
                    help="first, second, third, quarterfinal, semifinal, final")
    ap.add_argument("--delay", type=float, default=0.2)
    args = ap.parse_args()
    ensure_dirs()
    for y in args.years:
        crawl_year(y, args.delay, args.only_round)


if __name__ == "__main__":
    main()
