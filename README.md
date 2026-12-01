# KOC（キングオブコント）歴史データ

M-1グランプリ版（m1-omoroi / M-1_Grand_Pix）と同じ粒度を目指した、KOC の非公式データセットです。


## 出典

データファイルごとの出典リンクは [SOURCES.md](SOURCES.md) にまとめています。各データの著作権は元の権利者に帰属します。

## 免責事項

本リポジトリは **非公式・無保証** です。データの正確性・完全性・最新性を保証しません。本リポジトリおよび収録データの利用によって生じたいかなる損害についても、運用者は責任を負いません。

## 削除依頼・権利に関するお問い合わせ

削除依頼、誤りの指摘、権利に関するお問い合わせは、以下の **GitHub Issue または Pull Request** で送ってください。

- Issue: https://github.com/hokonoko/koc-data/issues/new
- Pull Request: https://github.com/hokonoko/koc-data/compare

内容を確認のうえ、速やかに対応します。

## データ

| ファイル | 内容 |
|---|---|
| data/koc/editions.csv | 各年の大会情報（2008–2026、19回） |
| data/koc/final_results.csv | 決勝結果＋準決勝進出（967行、owarai-data 由来） |
| data/koc/judge_scores.csv | 審査員別の生得点（745行） |
| data/koc/edition_judges.csv | 年ごとの審査員席次 |
| data/koc/judges.csv | 審査員マスタ |
| data/koc/rounds/{year}.json | 公式アーカイブから抽出した1回戦〜の出場者／合格者 |
| data/koc/offices.csv | コンビ名 → 事務所（複数ソース統合） |
| data/koc/office_master.json | コンビ名をキーにした事務所ルックアップ |
| data/koc/COVERAGE.md | 年別・ラウンド別の収録状況 |

## 再現手順

    uv sync
    uv run python scripts/fetch_owarai.py         # ① owarai-data から KOC 部分を抽出
    uv run python scripts/crawl_archive.py        # ② 公式アーカイブをクロール
    uv run python scripts/build_office_master.py  # ③ 事務所マスタを生成
    uv run python scripts/validate.py             # 検証・COVERAGE.md 生成

クローラーは年ごとに HTML 構造が違うため、時代別アダプターを持っています（modern / old_article / old_report_2008）。

## カバレッジの現実

- 決勝（2008–2026）：順位・得点・出番・ネタ名・審査員別得点・当時事務所まで完全に近い形で取得可。
- 準決勝：進出者名は取得可（owarai-data の 準決勝進出 行）。
- 1回戦〜：公式アーカイブに会場・日程単位の「出場者一覧」「合格者一覧」があり、名前単位で抽出可能。ただし事務所は一部のページにしか書かれていません。
- 事務所：決勝進出者は Wikipedia から当時所属を取得。1回戦全員分は M-1オモロイの belong との名前突き合わせで補完しています（年ごとの所属ではない点に注意）。

詳しくは DATA_NOTICE.md と生成された COVERAGE.md を参照してください。


## 追加取得手段（欠け部分の補完）

- scripts/crawl_wayback.py
  - Internet Archive のスナップショットから旧公式ページを復元
  - 2009年の1回戦個別ページ14セッションを取得済み
  - Wayback はレート制限がかかるため --delay 5 以上を推奨

- scripts/crawl_fan_semifinalists.py
  - タコムスコの準決勝進出者マトリクス（2008–2011）を取り込み
  - data/koc/fan_semifinalists.csv に保存

- scripts/crawl_commoncrawl.py
  - Common Crawl の複数インデックスを横断して旧ページを探索
  - data/koc/commoncrawl_index.json に収録URLを保存
