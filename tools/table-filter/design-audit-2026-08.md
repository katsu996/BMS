# 難易度表フィルタの設計調査と監査（2026年8月）

8月1日〜5日の調査10件と監査1件の要点。原記録はコミット `7947c29`。測定値と分類番号は調査当時のもので、現行の仕様やテストの閾値ではない。

## 8月1日：フィルタと表示設定

- `filter_table.py` は元表と設定を解決し、SQL で得た譜面ハッシュを使って絞り込み、レベル集計と行整形を行う。`build_pages_table.py` はその出力を受け取る。全体を説明する文書と、処理を呼び出すコードは区別する。
- 変速譜面を再公開する条件 `minbpm != maxbpm` では、どちらかが NULL の行も対象外になる。要件と実装の対応は `songdata.db` の `song` テーブルと `sql_where` を介して確認できる。
- `resolve_sql_where` の `const_bpm` / `var_bpm` と README を照合した際、識別子制限を無効化できるという旧記述に相違があった。`sql_where_disable_identifier_whitelist` は無視され、制限は常に有効。
- `pages_ui_config.json` の `index_table` は `load_pages_ui_config` を経て `browser_rows.json` の `meta.pages_ui` に入り、`check_browser_rows_pages_ui.py` が検証する。ブラウザは `mergeIndexTable` で列定義を組み立て、`tableColTitle` で見出しを決める。
- 列定義の正本は設定 JSON。`pages-index-column-runtime.js` の `DEFAULT_INDEX_TABLE` は古い生成物などで設定が欠けた場合の補完用で、既定値を変えるときは両者を合わせる。

## 8月3〜4日：beatoraja との互換性

- 同一譜面の判定は MD5 優先。厳格なデコード判定には `level` と十分な長さのハッシュが必要。独自レベルを `level` に反映したら、最終行からヘッダーの `level_order` を再生成しないと選曲画面にフォルダが出ないことがある。
- beatoraja → LR2oraja → Endless Dream の派生関係を調査。ゲージ・判定・IR 対応などの差と、楽曲 DB や SQL 仮想フォルダの共通点を分けて考える。
- 本体の `CommandBar` は `songinfo.db` 有効時に `information` と内部結合するため、未解析の曲が落ちる。一方、フィルタの `_query_allowed_hashes` は `song` のみを参照する。同じ BPM 条件でも結果が異なり得る。
- 仮想フォルダには `folder/default.json` の SQL 条件を使う案を採用。`folder` テーブルへの直接挿入は `SongUtils.crc32` によるパスのハッシュと親子関係の維持に依存するため避ける。
- `.json` の URL はヘッダーとして扱い、HTML なら `_resolve_bmstable_header_url` が `bmstable` メタタグから解決する。本体側の `.bmt` キャッシュは URL 文字列の SHA-256 がキーになる。

## 8月5日：難易度表ヘッダーと Pages 列設定の依存関係の監査

`docs/github-actions-songdata-table-filter.md` が複数の処理を説明しているだけでは、コード間の依存は判断できない。`filter_table.py` の構文解析に由来する接続54件のうち41件が分類をまたぎ、行整形・レベル正規化・元表解決などへの依存が確認された。

一方、**Pages の列設定は `filtered_header.json` を入力にしない**。次の経路を個別に確認した。

1. `filter_table.py` の `_write_outputs` がヘッダーを整形し、最終行に合わせて `level_order` を更新して `filtered_header.json` を書き出す。`docs/table/bmstable.html` からの参照は beatoraja 向けの入口。
2. `build_pages_table.py` は `filtered_data_enriched.json`（なければ `filtered_data.json`）と UI 設定を読み、`browser_rows.json` を生成する。列設定の検証もこのファイルに対して行う。

当時の難易度表 JSON 契約（C13）の全13項目から Pages の列設定・設定読み込み（C11・C8）への直接の接続は0件。両者は譜面行を介して関連するが、ヘッダーから列設定への誤った依存は見つからなかった。
