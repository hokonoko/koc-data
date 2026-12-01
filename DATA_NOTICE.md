# データ出典とライセンスに関する注意

このリポジトリのデータは以下の第三者ソースに由来します。公開リポジトリにする前に、各ソースの利用規約を確認してください。

| ソース | URL | 内容 | 備考 |
|---|---|---|---|
| gmmtea/owarai-data | https://github.com/gmmtea/owarai-data | 決勝結果・審査員別得点 | リポジトリに LICENSE の設定なし |
| Wikipedia キングオブコント | https://ja.wikipedia.org/wiki/キングオブコント | 決勝結果・当時所属事務所 | CC BY-SA 4.0（帰属・同一条件） |
| KOC 公式アーカイブ | https://archive.king-of-conte.com/ | 1回戦〜の出場者・合格者 | 主催者に著作権がある可能性 |
| タコムスコ | http://www.takomusuko.com/king-of-conte.htm | 2008–2011 準決勝進出者マトリクス | ファンページ。著作権・利用条件は要確認 |
| Internet Archive / Common Crawl | 旧公式ページのアーカイブ | 原ページの著作権は別途継承 |
| satory074/m1-omoroi | https://github.com/satory074/m1-omoroi | コンビの所属（belong） | LICENSE なし。年ごとの所属ではない |

## 方針（提案）

- スクリプト自体は MIT 等で公開可能です。
- 抽出したデータそのものの再配布は、上記ソースの規約次第です。最低限、出典 URL と取得日を全レコードに残してください（sources_owarai.json と各 rounds/{year}.json に記録しています）。
- 公開する場合は、Wikipedia 由来データについて CC BY-SA 4.0 に従うか、出典を明記した加工データにする安全策を検討してください。
- 公式サイトの出場者リストを大量に再配布する場合は、主催者への確認を推奨します。


## 公開リポジトリとしての運用

本リポジトリは非公式・無保証です。削除依頼、誤りの指摘、権利に関するお問い合わせは GitHub Issue または Pull Request で受け付けます。出典リンクの一覧は SOURCES.md を参照してください。
