# `docs/` ディレクトリ（GitHub Pages の公開ルート）

ここに置いたファイルが `https://<ユーザー>.github.io/<リポジトリ名>/` から配信されます。

- **生成物の案内**（[`table/index.html`](./table/index.html)）: ビルド後の JSON への直リンクと beatoraja 登録時の注意（索引はこの `docs/README.md`）。
- **トップ**（`index.html`）: `table/browser_rows.json` を読み、難易度表＋DB 列を表示。列設定は `meta.pages_ui`（ビルド時に [`table/pages_ui_config.json`](./table/pages_ui_config.json) を埋め込み）。仕様は [pages-ui-config.md](./pages-ui-config.md)。
- **統合難易度表別の曲数**（`level-stats.html`）: `table/level_stats.json` を読み込みます。
- **Jekyll を無効:** `.nojekyll`

## 目的別ガイド

| 目的 | ドキュメント |
|------|----------------|
| **`songdata.db` を更新して公開する** | [毎回の更新](github-releases-songdata.md#毎回の更新) · [Windows 初回設定・旧版からの移行](github-releases-songdata.md#windows-バッチの初回設定) · [コマンドで実行](github-releases-songdata.md#github-cli-でまとめて実行する) |
| 初めて公開する・beatoraja に登録する | [初回設定](../README.md#初回設定) |
| 元表・BPM 条件・独自レベルを変える | [設定を変える](../README.md#設定を変える) |
| 更新結果が反映されない | [DB と Release の確認](github-releases-songdata.md#反映されないとき) · [Actions の処理順](ci-github-pages-workflow.md) |
| 手元の DB で試す | [ローカル実行](../tools/table-filter/README.md#ローカル実行) |
| **フィルタの内部**（データフロー、出自メタ、beatoraja 互換） | [github-actions-songdata-table-filter.md](./github-actions-songdata-table-filter.md) |
| **`tools/table-filter/config/filter_config.json` のキー一覧** | [filter-config-schema.md](./filter-config-schema.md)（一覧は [../tools/table-filter/config/README.md](../tools/table-filter/config/README.md)） |
| **Pages トップの列・UI JSON** | [pages-ui-config.md](./pages-ui-config.md) |

## BMS / beatoraja 一般の補足

本リポジトリの **統合難易度表の運用・CI・設定** とは切り離した、BMS クライアントや難易度表まわりの背景メモは **[bms/](./bms/README.md)** にまとめています。

## その他の索引

| 内容 | ファイル |
|------|----------|
| GitHub Pages の仕組み・別リポジトリへ複製 | [github-pages-publish-guide.md](./github-pages-publish-guide.md) |
| beatoraja 向け難易度表 JSON の前提（本ツール出力の契約） | [beatoraja-jbmstable-table-json.md](./beatoraja-jbmstable-table-json.md) |
| フロント移行の判断材料 | [frontend-migration-costs.md](./frontend-migration-costs.md) |
