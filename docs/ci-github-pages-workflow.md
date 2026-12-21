# GitHub Actions: Pages デプロイの流れ（CI）

**手動で触る作業**（DB の配布、SQL、URL、Table URL、push）は **[ルートの README.md](../README.md)**。**Release へ `songdata.db` を載せる手順**は **[github-releases-songdata.md](./github-releases-songdata.md)**。

本文書は **`.github/workflows/pages.yml` がランナー上で何をするか**だけをまとめます。フィルタのアルゴリズムや JSON の列定義は **[github-actions-songdata-table-filter.md](./github-actions-songdata-table-filter.md)**（データフロー・出自メタ・beatoraja 互換など）へ分離しています。

## ワークフロー概要

定義ファイル: [.github/workflows/pages.yml](../.github/workflows/pages.yml)

| ジョブ | 役割 |
|--------|------|
| **build** | チェックアウト → `songdata.db` 取得 → `ruff` / ユニットテスト / 設定検証 → `filter_table.py` → `build_pages_table.py` → `browser_rows` 検証 → スモーク → `configure-pages` → `upload-pages-artifact` |
| **deploy** | `needs: build`。`actions/deploy-pages` のみ（[actions/deploy-pages](https://github.com/actions/deploy-pages) が推奨する **build / deploy 分離**。[starter-workflows の Pages 例](https://github.com/actions/starter-workflows/tree/main/pages) と同型） |

`main` への push または `workflow_dispatch` で起動します。[アップローダー](../tools/table-filter/public_songdata.py) は Release 公開後に `main` の `pages.yml` を呼び出し、返された実行 URL の完了を待ちます。Release 自体は起動条件ではありません。手動で再実行する場合は **Actions → Deploy GitHub Pages → Run workflow** から `main` を選びます。

## `songdata.db` の取得（毎回）

1. `gh release view` で同一リポジトリの Latest Release のタグを取得し、ログに表示します。
2. アップローダーが渡した `songdata_tag` と一致しなければ停止します。push や手動実行で未指定なら、この比較は行いません。
3. `gh release download` に手順 1 のタグを指定し、`songdata.db` だけをリポジトリ直下へ取得します。ダウンロード失敗時や `test -s songdata.db` で空ファイルを検出した場合は停止します。

取得対象は GitHub で **Latest** と表示される通常の Release です。タグ名やアセットの更新日時では選びません。意図した DB が使われない場合は [Release と実行ログの確認方法](github-releases-songdata.md#反映されないとき) を参照してください。

## `build` ジョブ内の処理順

`setup-uv` は `pyproject.toml` の `tool.uv.required-version` を参照します。`uv sync --locked` は `.python-version` の Python を使い、`uv.lock` が `pyproject.toml` と一致しなければ失敗します。Pages のテスト用 Node.js は `setup-node` が `.node-version` から取得します。各バージョンはローカル用の `mise.toml` と揃えてください。

| 順序 | 処理 | 入力 | 主な出力 |
|------|------|------|----------|
| 0 | `ruff check` / `check_filter_config_example_sync.py` / `unittest` / `node --test` | `tools/table-filter/` | 静的解析・テスト・`config/filter_config.example.json` のキー整合 |
| 1 | `filter_table.py` | `tools/table-filter/config/filter_config.json`、**`songdata.db`（CI では必須）** | `docs/table/filtered_data.json`、`filtered_data_enriched.json`、`filtered_header.json`、`level_stats.json`（フィルタが走った場合） |
| 2 | `build_pages_table.py` | 同上、`filtered_data_enriched.json`（無ければ `filtered_data.json`）、`songdata.db` | `docs/table/browser_rows.json` |
| 3 | `check_browser_rows_pages_ui.py` | `browser_rows.json` | `meta.pages_ui` 不備なら **終了コード 1** |
| 4 | `smoke_check_outputs.py` | 生成済み `docs/table/*.json` | 空データ・ヘッダー不備なら **終了コード 1** |
| 5 | `configure-pages` / `upload-pages-artifact` | `docs/` 全体 | Pages 用アーティファクト |
| 6 | **deploy ジョブ** の `deploy-pages` | 上記アーティファクト | サイト公開 |

### 終了コード・DB 周りの要点

- **ワークフローでは DB が必須です。** `enabled: false` や `FILTER_CI_ALLOW_MISSING_SONGDATA=1` でも、スクリプト実行前のダウンロードと非空チェックは省略されません。
- `filter_table.py` は `enabled: false` または元表 URL が空なら処理をスキップします。ローカルでは DB がなくても `skip_if_no_songdata: true`（既定）ならスキップします。
- **`beatoraja_empty_rows_policy: fail`（既定）:** beatoraja 向けデータが 0 件なら **`filter_table.py` は終了コード 1**。
- **`build_pages_table.py`:** 入力データ JSON が両方無い場合は **空の `browser_rows.json`**（理由を `meta` に記録）を書き、**そのステップ自体は**失敗させません（前段で `filter_table` が落ちていればそこで止まる想定）。

## 「Failed to queue workflow run. Please try again.」

GitHub UI で手動実行しようとしたときの **汎用エラー**です。多くは **一時的なキュー障害**。[GitHub Status](https://www.githubstatus.com/) を確認し、再試行してください。

それでも続く場合: (1) `concurrency: group: pages` の **別 run が長時間キュー／実行中**で詰まっていないか、(2) **Settings → Pages** の **Source が GitHub Actions** か、(3) 組織ポリシーで **環境 `github-pages` や `workflow_dispatch` が制限**されていないか、を確認してください。

## 関連リンク

- [github-releases-songdata.md](./github-releases-songdata.md) — バッチの設定、公開対象、失敗時の再実行
- [github-actions-songdata-table-filter.md](./github-actions-songdata-table-filter.md) — フィルタ内部、出自メタ、`browser_rows.json` の `meta`、beatoraja 互換
- [filter-config-schema.md](./filter-config-schema.md) — `filter_config.json` のキー一覧
