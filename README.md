# 入札の週報(小さな IT・Web・翻訳の官公需)

公開サイト: https://k-okamoto213.github.io/jp-tender-weekly/

- [最新の週報](https://k-okamoto213.github.io/jp-tender-weekly/weeks/2026-W50.html) / [過去の週報の一覧](https://k-okamoto213.github.io/jp-tender-weekly/archive.html)
- [キーワード別・都道府県別の一覧](https://k-okamoto213.github.io/jp-tender-weekly/topics.html) / [このサイトについて](https://k-okamoto213.github.io/jp-tender-weekly/about.html)

国・独立行政法人・大学・自治体の入札公告のうち、件名に「ホームページ」「システム開発」「翻訳」「生成AI」などを含む案件を、毎週月曜に自動でまとめる無料の週報です。

- 出典: [官公需情報ポータルサイト](https://www.kkj.go.jp/s/)(中小企業庁)の検索API。週 1 回・語ごとに 1 回だけ呼びます。
- 更新の受け取り: [RSS(Atom)](https://k-okamoto213.github.io/jp-tender-weekly/feed.xml)、またはこのリポジトリの Watch → Custom → Releases。
- 仕組み: `.github/workflows/publish.yml`(週次の取得・生成・公開・Release)、`check.yml`(毎日の自己点検と `data/metrics.csv` への記録、失敗で issue)。
- 限界: ポータルはすべての公告の掲載を保証しません。件名の語で機械的に選んでいます。参加の判断は必ず原文で。

コードは MIT License。公告の内容の権利は各発注機関に帰属します。
