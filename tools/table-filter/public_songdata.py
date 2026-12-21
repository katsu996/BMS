"""公開可能な譜面情報だけで songdata.db を作り、GitHub CLI で Pages を更新する。"""

from __future__ import annotations

import argparse
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

# 新しい DB 列が追加されても自動公開しない。元 DB のパス・タグ・お気に入り等は対象外。
PUBLIC_COLUMNS = (
    "md5 sha256 title subtitle genre artist subartist level difficulty "
    "maxbpm minbpm length mode judge feature content date notes charthash"
).split()


def public_columns(db: sqlite3.Connection, schema: str = "main") -> list[str]:
    columns = {row[0].lower() for row in db.execute("SELECT name FROM pragma_table_info('song', ?)", (schema,))}
    return [name for name in PUBLIC_COLUMNS if name in columns]


def prepare_database(source: Path, output: Path) -> None:
    if not source.is_file() or not source.stat().st_size:
        raise ValueError(f"DB が見つからないか空です: {source}")
    with closing(sqlite3.connect(output, uri=True)) as db:
        db.execute("ATTACH DATABASE ? AS original", (source.resolve().as_uri() + "?mode=ro",))
        if db.execute("PRAGMA original.quick_check").fetchone() != ("ok",):
            raise ValueError("SQLite の整合性チェックに失敗しました。")
        columns = public_columns(db, "original")
        missing = {"md5", "sha256", "minbpm", "maxbpm"}.difference(columns)
        if missing:
            raise ValueError(f"song テーブルの必須列がありません: {', '.join(sorted(missing))}")
        db.execute(f"CREATE TABLE song AS SELECT {', '.join(columns)} FROM original.song")
        if not db.execute(
            "SELECT 1 FROM song WHERE (length(trim(md5)) = 32 AND trim(md5) NOT GLOB '*[^0-9a-fA-F]*') "
            "OR (length(trim(sha256)) = 64 AND trim(sha256) NOT GLOB '*[^0-9a-fA-F]*') LIMIT 1"
        ).fetchone():
            raise ValueError("有効な譜面ハッシュがありません。beatoraja で再スキャンしてください。")


def publish(source: Path, repo: str) -> None:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*/(?!\.{1,2}$)[A-Za-z0-9_.-]+", repo):
        raise ValueError("SONGDATA_REPO または --repo に公開先を OWNER/REPO 形式で指定してください。")
    print(f"公開先: {repo} / 入力: {source}", flush=True)
    subprocess.run(
        ["gh", "auth", "status", "--hostname", "github.com", "--active"], check=True, stdout=subprocess.DEVNULL
    )
    target = ["-R", f"github.com/{repo}"]
    with tempfile.TemporaryDirectory() as directory:
        prepare_database(source, Path(directory) / "songdata.db")
        tag = datetime.now(timezone.utc).strftime("songdata-%Y-%m-%d-%H%M%S-%f")
        print(f"DB 検証完了。公開用コピーをアップロードします: {tag}", flush=True)
        # gh は添付を完了してからドラフトを公開する。既存アセットは削除しない。
        subprocess.run(
            ["gh", "release", "create", tag, "songdata.db", *target, "--target=main", "--latest", "-n", "songdata.db"],
            cwd=directory,
            check=True,
        )

    print("Release 公開完了。Pages を起動します。以降の失敗時は Actions を確認してください。", flush=True)
    result = subprocess.run(
        ["gh", "workflow", "run", "pages.yml", *target, "--ref", "main", "-f", f"songdata_tag={tag}"],
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    # 「最新の実行」を検索すると、同時に起動した別の push を監視する可能性がある。
    url = result.stdout.strip()
    match = re.fullmatch(rf"https://github\.com/{re.escape(repo)}/actions/runs/([0-9]+)", url, re.IGNORECASE)
    if not match:
        raise ValueError("Actions 起動済みですが実行 URL を取得できません。gh を更新し、Actions を確認してください。")
    print(f"デプロイ待機中: {url}", flush=True)
    subprocess.run(["gh", "run", "watch", match[1], *target, "--exit-status"], check=True)
    print(f"Pages 公開成功: {tag}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-R", "--repo", default=os.getenv("SONGDATA_REPO", ""))
    parser.add_argument("--db", "-SongdataPath", type=Path, default=Path("songdata.db"))
    args = parser.parse_args()
    try:
        publish(args.db, args.repo)
    except (OSError, sqlite3.Error, ValueError, subprocess.CalledProcessError) as exc:
        print(f"更新を完了できませんでした: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
