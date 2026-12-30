# BMS ｜ K Original難易度表

beatoraja の `songdata.db` と複数の難易度表を照合し、手元にある譜面を 1 つの表にまとめます。現在の設定では **BPM が変化しない譜面**だけを残し、独自レベル K1〜K31 に振り分けます。

## `songdata.db` を更新する

**DB の更新だけなら、コミットも push も不要です。** 初めて公開する場合は [初回設定](#初回設定) から始めてください。

1. beatoraja で楽曲フォルダを再スキャンし、完了したらアプリを終了します。
2. `songdata.db` の隣の **`upload-songdata-github-release.bat` をダブルクリック**します。
3. **「Pages 公開成功」** と表示されたら、beatoraja で **難易度表読み込み** を実行します。

DB の検証、公開用コピーの作成、Release へのアップロード、Pages のデプロイと結果確認まで自動です。[macOS / Linux でも同じ処理を実行](docs/github-releases-songdata.md#github-cli-でまとめて実行する) できます。

> [!IMPORTANT]
> [旧バッチからの移行・初回設定](docs/github-releases-songdata.md#windows-バッチの初回設定) が必要です。新バッチはパスやお気に入りを除外しますが、[全譜面の曲名やハッシュなど](docs/github-releases-songdata.md#何が公開されるか) は公開します。過去の Release は変更しません。

## 初回設定

1. GitHub の **Settings → Pages → Build and deployment → Source** で **GitHub Actions** を選びます。
2. [Windows バッチの初回設定](docs/github-releases-songdata.md#windows-バッチの初回設定) に沿って GitHub CLI と Python を用意し、最初の DB を公開します。
3. **Settings → Pages** に表示されたサイトを開き、ページ下部の **beatoraja 用難易度表ヘッダー** のリンク先をコピーします。
4. beatoraja の **設定 → リソース → Table URL** にその URL を追加し、**難易度表読み込み** を実行します。次回から URL の再登録は不要です。

Table URL の例：`https://<ユーザー名>.github.io/<リポジトリ名>/table/filtered_header.json`

## 設定を変える

設定を変更したら `main` に push します。Actions が **Latest** の `songdata.db` を使って表を作り直すので、DB に変更がなければ再アップロードは不要です。

| 変えたいもの | 編集するファイル | 設定キー |
|---|---|---|
| 譜面の絞り込み | [filter_config.json](tools/table-filter/config/filter_config.json) | `sql_where`。`sql_where_preset` を指定するとそちらが優先（等速 `const_bpm`、変速 `var_bpm`） |
| 表名・フォルダの接頭辞・サイト名 | [filter_config.json](tools/table-filter/config/filter_config.json) | `output_header_name`、`beatoraja_folder_tag`、`page_title` |
| 元の難易度表・独自レベル | [source_tables.json](tools/table-filter/config/source_tables.json) | 表ごとに `header_url`、`display_name`、`short_name`、`custom_level_mapping` を指定 |
| 一覧の列幅・初期表示・列順 | [pages_ui_config.json](docs/table/pages_ui_config.json) | `column_widths`、`column_visible_defaults`、`index_table`（[設定方法](docs/pages-ui-config.md)） |

例：通常難易度表の `"12": 18` は、元のレベル 12 を K18 に変換します。同じ譜面が複数の表にある場合は、数値として最も高い独自レベルを採用します。

## 更新結果を確認する

- **一覧**：サイトのトップで曲名を検索します。絞り込んだ状態は [URL で共有](docs/pages-ui-config.md#一覧の-url-クエリ) できます。
- **曲数**：ページ下部の **統合難易度表別の曲数**（`level-stats.html`）を開きます。beatoraja と比較するときは **重複除去後** の件数を見ます。
- **曲が出ない**：元表にあるか、DB の譜面と `md5` または `sha256` が一致するか、BPM 条件に合うかを確認します。URL の `?src=` や `?cl=` が空の場合は、`?` 以降を外して開き直します。
- **以前の表のまま／Actions が失敗**：[DB の反映を確認する](docs/github-releases-songdata.md#反映されないとき) を参照してください。

## 詳細資料

[ドキュメント一覧](docs/README.md) · [設定キー一覧](docs/filter-config-schema.md) · [フィルタの仕組み](docs/github-actions-songdata-table-filter.md) · [Actions の処理順](docs/ci-github-pages-workflow.md) · [別リポジトリでの公開](docs/github-pages-publish-guide.md)

## 依存関係の脆弱性監査

固定した uv 0.13.17 でロック済みの公開依存関係を OSV に照会します。脆弱性が検出された場合は終了コードが非ゼロになり、無視せず確認します。

```sh
uv audit --locked
# または
uv run --locked poe audit
```
