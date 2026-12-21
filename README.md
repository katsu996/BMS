# BMS ｜ K Original難易度表

beatoraja の `songdata.db` と複数の難易度表を照合し、手元にある譜面を 1 つの表にまとめます。現在の設定では **BPM が変化しない譜面**だけを残し、独自レベル K1〜K31 に振り分けます。

## `songdata.db` を更新する

**DB の更新だけなら、コミットも push も不要です。** 初めて公開する場合は [初回設定](#初回設定) から始めてください。

> [!WARNING]
> 公開リポジトリでは誰でも Release から DB をダウンロードできます。Pages の `browser_rows.json` にも譜面のパスが含まれます。公開できない情報がある場合は [ローカルで実行](tools/table-filter/README.md#ローカル実行) してください。

1. **譜面を読み込む。** beatoraja で楽曲フォルダを再スキャンし、完了したら beatoraja を終了します。
2. **DB をアップロードする。** Windows で設定済みなら `songdata.db` の隣にある `upload-songdata-github-release.bat` をダブルクリックします。初めてなら [ブラウザで公開する手順](docs/github-releases-songdata.md#ブラウザで公開する) が簡単です。
3. **Pages に反映する。** 更新した Release に **Latest** が付いたら、GitHub の **Actions → Deploy GitHub Pages → Run workflow** で `main` を選び、実行します。`deploy` が成功したら、beatoraja で **難易度表読み込み** を実行します。

Release を更新しただけでは Pages は変わりません。[GitHub CLI で手順 2 と 3 をまとめて実行](docs/github-releases-songdata.md#github-cli-でまとめて実行する) すれば、手動で Actions を起動する必要はありません。

## 初回設定

1. GitHub の **Settings → Pages → Build and deployment → Source** で **GitHub Actions** を選びます。
2. [DB の更新手順](docs/github-releases-songdata.md) に沿って初回の公開を行います。Windows で繰り返し使う場合は [バッチの初回設定](docs/github-releases-songdata.md#windows-バッチの初回設定) が便利です。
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
