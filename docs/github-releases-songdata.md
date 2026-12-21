# `songdata.db` を更新して Pages に反映する

## 毎回の更新

[初回設定](#windows-バッチの初回設定) が済んだ Windows では、次の 3 ステップです。

1. beatoraja で楽曲フォルダを再スキャンし、完了したらアプリを終了します。
2. `songdata.db` と同じフォルダの **`upload-songdata-github-release.bat` をダブルクリック**します。
3. **「Pages 公開成功」** と表示されたら、beatoraja で **難易度表読み込み** を実行します。

Git へのコミット、push、Actions の手動実行は不要です。途中で画面を閉じた場合は、再度アップロードする前に [Actions の実行履歴](#反映されないとき) を確認してください。

## Windows バッチの初回設定

**公開先の準備**：この版の [pages.yml](../.github/workflows/pages.yml) を公開先の `main` に反映し、**Settings → Pages → Source** を **GitHub Actions** に設定します。旧版のワークフローは `songdata_tag` 入力を受け取れません。

### 1. GitHub CLI と Python を用意する

[GitHub CLI](https://cli.github.com/) と [Python 3](https://www.python.org/downloads/windows/) をインストールします。Python は 3.14 推奨です。追加の Python パッケージや Git の clone は不要です。`winget` が使える場合：

```bat
winget install --id GitHub.cli -e
winget install --id Python.Python.3.14 -e
```

### 2. ログインして公開先を保存する

新しいコマンドプロンプトで次を実行します。`OWNER/REPO` は **自分が公開するリポジトリ**（このリポジトリなら `katsu996/BMS`）に置き換えてください。

```bat
gh auth login --hostname github.com --web
setx SONGDATA_REPO "OWNER/REPO"
```

Release の作成と Actions の実行ができるアカウントでブラウザ認証します。`setx` は次に開くウィンドウから有効です。保存するのは公開先の名前だけです。

### 3. 2 ファイルをコピーする

次のファイルを beatoraja の `songdata.db` と同じフォルダへコピーし、[毎回の更新](#毎回の更新) を実行します。GitHub から個別に取得する場合は各ファイルの **Download raw file** を使います。

- [scripts/upload-songdata-github-release.bat](../scripts/upload-songdata-github-release.bat)
- [tools/table-filter/public_songdata.py](../tools/table-filter/public_songdata.py)

初回の公開後は [Table URL の登録](../README.md#初回設定) が必要です。

> [!IMPORTANT]
> **旧バッチからの移行**：`.bat` を上書きし、`.py` を追加します。新バッチは旧 `.ps1` と `upload-songdata-github-release.secrets.txt` を読みません。旧トークンが他で使われていないことを確認して GitHub で失効させ、手元の旧ファイルを削除してください。リポジトリ外のファイルは自動削除されません。

## GitHub CLI でまとめて実行する

macOS / Linux やターミナルからも同じ処理を実行できます。`gh auth login --hostname github.com --web` を済ませ、リポジトリ直下から次を実行します。Windows では `python3` を `py -3` に読み替えます。

```bash
python3 tools/table-filter/public_songdata.py --repo OWNER/REPO --db "/path/to/songdata.db"
```

`--repo` を省略すると `SONGDATA_REPO`、`--db` を省略すると作業ディレクトリの `songdata.db` を使います。Windows バッチでは `-SongdataPath` も `--db` の別名として使えます。タグは自動生成、対象ブランチは `main` 固定です。

## 何が公開されるか

1. **検証**：GitHub CLI の認証を確認し、元の DB を読み取り専用で開きます。SQLite の `quick_check`、`song` の必須列（`md5`、`sha256`、`minbpm`、`maxbpm`）、有効な譜面ハッシュが 1 件以上あることを確認します。
2. **公開用コピー**：一時フォルダに `song` の [公開対象列](../tools/table-filter/public_songdata.py) だけを持つ新しい `songdata.db` を作ります。`folder` テーブル、ローカルパス、画像・音声ファイル名、個人タグ、お気に入りなどは含めません。元の DB は変更しません。
3. **Release**：UTC の日時入りタグで `gh release create` を実行します。添付完了後に Latest として公開し、同日中でも既存の Release を上書きしません。
4. **デプロイ**：`gh workflow run` で `main` の `pages.yml` を起動し、作成したタグを渡します。`gh run watch --exit-status` でその実行だけを監視します。別の Release がすでに Latest になっていれば、取り違えを防ぐためビルドは停止します。

> [!WARNING]
> 公開リポジトリでは誰でも添付 DB を取得できます。公開用コピーにも **絞り込み前の全譜面** の曲名・アーティスト・ハッシュ・更新日時などが残ります。これは beatoraja のバックアップではありません。過去の Release の添付や既存のダウンロード済みコピーは変更されません。

独自の `sql_where` が `path` や `favorite` など公開対象外の列を参照している場合は、公開前に [条件を変更](../README.md#設定を変える) してください。公開せずに使う場合は [ローカル実行](../tools/table-filter/README.md#ローカル実行) を参照してください。

## 反映されないとき

| 症状 | 対応 |
|---|---|
| `gh` / `py` / `python` が見つからない | インストール後に新しいコマンドプロンプトで `gh --version` と `py -3 --version` または `python --version` を確認します。 |
| 認証・権限エラー | `gh auth status` と `SONGDATA_REPO` を確認します。`gh run watch` は fine-grained PAT に対応しないため、ブラウザ認証を使います。 |
| DB 検証で停止 | 対象ファイルが beatoraja の `songdata.db` か確認し、再スキャン後にアプリを終了します。検証失敗時はアップロードしません。 |
| Release 公開後に停止 | まず **Actions → Deploy GitHub Pages** を開きます。実行中ならそのまま待ちます。実行 URL が返らない場合は GitHub CLI を最新版に更新してください。 |
| 公開したのに実行履歴がない | `main` の `pages.yml` を確認し、[手動で Pages に反映](#pages-に反映する) します。再アップロードは不要です。 |
| ビルドが失敗 | `build` の **Download songdata.db from latest GitHub Release** にある `Latest release (for logs):` を確認します。元表の取得失敗や絞り込み結果が 0 件の場合も [公開は止まります](ci-github-pages-workflow.md)。 |

## Pages に反映する

**手動で再実行する場合のみ**、対象の Release に **Latest** が付き、**Assets** に空でない `songdata.db` があることを確認します。**Actions → Deploy GitHub Pages → Run workflow** で `main` を選び、入力欄は空のまま実行します。`build` と `deploy` の成功を確認してください。

## ブラウザで公開する

バッチを使えない場合は **公開してよい DB を別途用意**し、**Releases → Draft a new release** で未使用のタグと `main` を選びます。`songdata.db` を添付し、アップロード完了後にプレリリースではない通常の Latest として公開します。続いて [Pages に反映](#pages-に反映する) します。

この方法では **DB の検証も非公開列の除去も行われません**。beatoraja の元 DB をそのまま添付しないでください。Release の公開だけでは Actions は起動しません。
