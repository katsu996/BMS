# 別リポジトリで GitHub Pages に公開する手順

**本リポジトリで日々行う手動作業**（DB 差し替え、SQL、URL、push、Table URL 登録など）は **[ルートの README.md](../README.md)** に集約しています。本文書は **Pages の公開の仕組み**と、**別の空リポジトリにこのテンプレートを複製する**ときの手順に重点を置きます。

beatoraja の難易度表 JSON などを **HTTPS で直リンク**できる場所に置く用途を想定しています。公開用リポジトリは **公開（Public）** にすると、無料の GitHub Pages で誰でも取得できます。

## 前提

- 公開用 GitHub アカウントと、空または専用の **リポジトリ**（例: `username/bms-difficulty-tables`）
- 難易度表の URL は本体側の仕様上、**`https://...` で `.json` で終わる**パスが扱いやすいです（例: `https://username.github.io/bms-difficulty-tables/my-table.json`）

## 方式の選び方

| 方式 | 向いていること |
|------|----------------|
| **GitHub Actions でデプロイ**（本リポジトリ同梱のワークフロー） | `main` へ push するたびに自動公開。設定はリポジトリ内で完結。 |
| **ブランチ「Deploy from a branch」** | Actions を使わず、`gh-pages` ブランチや `main` の `/docs` をそのまま公開。 |

以下では **GitHub Actions** を推奨手順として書きます（別リポジトリへこのファイル一式をコピーすれば再現できます）。

## 手順（新しい公開用リポジトリ）

### 1. リポジトリを作成

GitHub で **Public** リポジトリを作成します。名前は任意（例: `bms-difficulty-tables`）。

### 2. このテンプレートのファイルをコピー

公開用リポジトリのルートに、次を置きます（本リポジトリからコピー）。

| パス | 役割 |
|------|------|
| `.github/workflows/pages.yml` | Latest Release から DB を取得し、テスト・表の生成・検証後に `docs/` を公開 |
| `.gitignore` | リポジトリ直下の `songdata.db` や生成 JSON を Git の管理対象から除外 |
| `pyproject.toml`、`uv.lock`、`ruff.toml`、`.python-version`、`.node-version` | ワークフローで使う Python・uv・Node.js のバージョン、開発依存、静的解析の設定 |
| `docs/.nojekyll` | Jekyll を無効化し、**そのまま静的ファイル**として配信する |
| `docs/` 以下の JSON や HTML | 公開したい中身（難易度表 JSON はここに配置、または Actions で `docs/table/` に生成） |
| `tools/table-filter/` | 同梱ワークフローで必須。テスト・設定・難易度表の生成に使用 |
| `scripts/`（任意） | Windows バッチで DB をアップロードする場合に使用。認証情報はコピーしない |

### 3. GitHub Pages のソースを「GitHub Actions」にする

1. リポジトリの **Settings → Pages**
2. **Build and deployment** の **Source** で **GitHub Actions** を選択

初回はワークフロー実行後に反映されます。

### 4. `main` と Latest Release を用意する

- **新しいリポジトリに `main` がある場合**：先に [ブラウザで `songdata.db` を Release に添付](github-releases-songdata.md#ブラウザで公開する) し、下記の push で公開します。手動実行は不要です。
- **空のリポジトリの場合**：先に下記の push で `main` を作ります。初回の Actions は Release がないため DB 取得で失敗します。その後 [DB をアップロードし、Actions を手動実行](github-releases-songdata.md) してください。

```bash
git add .
git status --short  # DB やトークンを含めていないか確認
git commit -m "ci: 難易度表を GitHub Pages に公開する"
git push -u origin main
```

**Actions** タブで `Deploy GitHub Pages` が成功すると、**Settings → Pages** に表示される **サイトの URL**（例: `https://<user>.github.io/<repo>/`）で公開されます。

### 5. beatoraja に URL を登録

beatoraja の **設定 → リソース → Table URL** に `https://<user>.github.io/<repo>/table/filtered_header.json` を追加し、**難易度表読み込み**を実行します。

次回からは [DB の更新や設定変更](../README.md) だけで同じ URL の表を更新できます。

## ローカルでのファイル配置のコツ

- **サイトのルート**は `docs/` です。`docs/foo.json` → `https://<user>.github.io/<repo>/foo.json`
- リポジトリ直下に JSON を置いても、**このワークフローでは公開されません**（アップロード対象は `docs/` のみ）。JSON は `docs/` に置くか、Actions で `docs/` 以下に生成してください。
- 大きなバイナリや生成物を Pages に載せる場合は、リポジトリサイズと利用規約に注意してください。

## トラブルシューティング

- **404 になる**: デプロイ完了まで数分待つ。`Actions` が緑か確認する。URL のパスが `docs` 内の相対パスと一致しているか確認する。
- **JSON がダウンロードされない / 変な MIME**: `docs/.nojekyll` があるか確認する（Jekyll がファイルを触らないようにする）。
- **プライベートリポジトリ**: Pages の無料利用は公開サイトになるため、**Private リポジトリの Pages** は GitHub のプランによって挙動が異なります。難易度表を世界中に読ませる用途なら **Public リポジトリ**が簡単です。

## 参考（GitHub 公式）

- [GitHub Pages のドキュメント](https://docs.github.com/ja/pages/getting-started-with-github-pages/github-pages-basics)
- [静的サイトを GitHub Pages に公開する](https://docs.github.com/ja/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site#publishing-with-a-custom-github-actions-workflow)
