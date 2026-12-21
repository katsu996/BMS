# `songdata.db` を更新して Pages に反映する

beatoraja で楽曲フォルダを再スキャンし、完了したらアプリを終了します。更新した `songdata.db` を **同じリポジトリの Latest Release** に載せ、GitHub Actions で難易度表を作り直します。DB は Git にコミットしません。

> [!WARNING]
> 公開リポジトリでは DB 全体を誰でもダウンロードできます。`song.path` や `folder.path` にユーザー名などが含まれていないか、アップロード前に確認してください。Pages の一覧用 JSON にも一致した譜面の `song` の全列が入ります。列を非表示にしてもデータは残ります。

| 使い方 | 更新のたびに行うこと |
|---|---|
| [ブラウザ](#ブラウザで公開する)（インストール不要） | 新しい Release に DB を添付 → Actions を実行 |
| [Windows バッチ](#windows-バッチの初回設定)（初回のみ設定） | `.bat` をダブルクリック → Actions を実行 |
| [GitHub CLI](#github-cli-でまとめて実行する) | コマンドで Release 作成と Actions 起動をまとめて実行 |

## ブラウザで公開する

1. GitHub で対象リポジトリの **Releases → Draft a new release** を開きます。初回は **Create a new release** から進みます。
2. **Choose a tag** で未使用のタグ（例：`songdata-2026-06-01`）を作り、**Target** に `main` を選びます。同日中の再更新なら末尾に `-2` などを付けます。
3. 添付欄に **`songdata.db`** をドラッグし、アップロード完了を待ちます。圧縮やファイル名の変更は不要です。
4. **Set as a pre-release** はオフ、**Set as the latest release** はオンにして **Publish release** を押し、[Pages に反映](#pages-に反映する) します。

## Windows バッチの初回設定

1. [scripts/](../scripts/) の次の 3 ファイルを、**リポジトリ外**の `songdata.db` と同じフォルダにコピーします。

   ```text
   songdata.db
   upload-songdata-github-release.bat
   upload-songdata-github-release.ps1
   upload-songdata-github-release.secrets.txt
   ```

2. GitHub の個人設定で [Fine-grained personal access token](https://github.com/settings/personal-access-tokens/new) を作成します。**Repository access** はアップロード先のリポジトリだけを選び、**Repository permissions → Contents** を **Read and write** にします。
3. 発行直後に表示されるトークンをコピーし、以下の手順で保存します。

### `secrets.txt` の書き方（詳細・手順）

**コピー先**の `upload-songdata-github-release.secrets.txt` をメモ帳で開き、次の 2 行を丸ごと置き換えて UTF-8 で保存します。ファイル名は変えません。

| 行 | 書く内容 |
|---|---|
| 1 | `ghp_REPLACE_ME` を消し、発行したトークンの全文を貼り付ける |
| 2 | アップロード先の `所有者/リポジトリ名`（例：`octocat/BMS`） |

リポジトリ内の原本は Git 管理対象です。**原本にトークンを書かず、コピーした認証ファイルも共有・添付しないでください。**

### 毎回の更新

`upload-songdata-github-release.bat` をダブルクリックし、アップロードが終わったら [Pages に反映](#pages-に反映する) します。実行結果を確認したい場合は、同じフォルダでコマンドプロンプトを開いて `.bat` を実行し、`Done.` と表示されるのを確認します。

既定のタグは `songdata-YYYY-MM-DD` です。**同日中に再実行すると、既存の同名アセットを削除してからアップロードします。** 前の DB を残す場合は、未使用のタグを指定してください。

```bat
upload-songdata-github-release.bat songdata-2026-06-01-2
```

## Pages に反映する

1. **Releases** で、更新した Release に **Latest** が付き、**Assets** に空でない `songdata.db` があることを確認します。
2. **Actions → Deploy GitHub Pages → Run workflow** で `main` を選び、**Run workflow** を押します。`note` は空欄で構いません。
3. `build` と `deploy` が成功したら、Pages の一覧を開きます。beatoraja に登録済みなら **難易度表読み込み** を実行します。[初回の Table URL 登録](../README.md#初回設定) は一度だけです。

Release の公開・差し替えだけでは Actions は起動しません。代わりに、アップロード後に `main` へ設定変更を push した場合は自動で起動するので、手動実行は不要です。

## GitHub CLI でまとめて実行する

初回は [GitHub CLI](https://cli.github.com/) で `gh auth login` を実行します。対象リポジトリで Release を作成し、Actions を実行できるアカウントを使ってください。

**`songdata.db` があるフォルダ**で、`OWNER/REPO` を公開先に置き換えて実行します（Bash / zsh）。日時入りの新しいタグを使うので、前の Release は残ります。

```bash
repo='OWNER/REPO'
test -s songdata.db &&
  gh release create "songdata-$(date +%Y-%m-%d-%H%M%S)" songdata.db -R "$repo" --latest --notes 'songdata.db' &&
  gh workflow run pages.yml -R "$repo" --ref main -f note=songdata
```

DB がないときや空のときは何も送信しません。Release の作成に成功した場合だけ Actions を起動します。**コマンドの成功は公開完了ではありません。** Actions で `deploy` の成功を確認してください。起動だけ失敗した場合は、再アップロードせず [手動で実行](#pages-に反映する) します。

## 反映されないとき

| 症状 | 確認すること |
|---|---|
| 新しい実行履歴がない | アップロード後に [Run workflow](#pages-に反映する) を押したか。対象ブランチは `main` か。 |
| 古い DB が使われる | `build` の **Download songdata.db from latest GitHub Release** を開き、`Latest release (for logs):` のタグを確認。古い Release の添付だけを変えても Latest は切り替わりません。 |
| DB のダウンロードで失敗 | Latest の **Assets** に `songdata.db` があるか、サイズが 0 でないか。ドラフトやプレリリースは対象外です。 |
| バッチで `401` / `403` | トークンの有効期限、対象リポジトリ、Contents の書き込み権限、認証ファイルの 2 行を確認。 |
| `build` 以降で失敗 | [Actions の処理順](ci-github-pages-workflow.md) で失敗したステップを確認。元表の取得失敗や [絞り込み結果が 0 件](github-actions-songdata-table-filter.md) の場合も公開は止まります。 |

## ローカルだけで使う場合

[ローカル実行](../tools/table-filter/README.md#ローカル実行) ではリポジトリ直下に `songdata.db` をコピーするだけで、Release は不要です。逆に GitHub の Latest から取得する場合は、リポジトリ直下で次を実行します。既存の DB は上書きせず、必要なら先に別名で退避してください。

```bash
gh release download -p songdata.db
```

## 補足

<details>
<summary>Windows バッチで DB のパスやブランチを指定する</summary>

`-SongdataPath` を省略すると、バッチと同じフォルダ、次にその親フォルダの順で `songdata.db` を探します。新しいタグの作成先は既定で `main` です。

```bat
upload-songdata-github-release.bat -SongdataPath "D:\beatoraja\songdata.db" -DefaultBranch main
```

</details>

<details>
<summary>既存の Release に REST API で添付する</summary>

[Release 作成 API](https://docs.github.com/en/rest/releases/releases#create-a-release) が返す `upload_url` から末尾の `{?name,label}` を取り除いた値を `UPLOAD_URL` に設定します。`TOKEN` は対象リポジトリの Contents 書き込み権限を持つトークンです。同名のアセットがある場合は上書きできません。

```bash
curl -fsS -X POST -H "Authorization: Bearer ${TOKEN}" \
  -H 'Content-Type: application/octet-stream' \
  --data-binary '@songdata.db' "${UPLOAD_URL}?name=songdata.db"
```

[アセットのアップロード API](https://docs.github.com/en/rest/releases/assets#upload-a-release-asset) が成功したら、Latest を確認し、[Pages に反映](#pages-に反映する) します。

</details>

参考：[Release アセットのサイズ上限（1 ファイル 2 GiB 未満）](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases)
