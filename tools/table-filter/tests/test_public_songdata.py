"""実際の SQLite とモックした gh で、公開範囲・実行順・失敗時の停止を検証する。"""

import sqlite3
import subprocess
import tempfile
import unittest
from contextlib import closing, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from build_pages_table import _join_songdata
from public_songdata import publish

REPO = "example/BMS"
RUN_URL = f"https://github.com/{REPO}/actions/runs/50296244718"


class TestPublicSongdata(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory(prefix="譜面 #"))
        self.source = Path(tmp) / "songdata.db"
        self.gh = self.enterContext(patch("public_songdata.subprocess.run"))
        self.enterContext(redirect_stdout(StringIO()))
        with closing(sqlite3.connect(self.source)) as db:
            db.execute("CREATE TABLE folder (path TEXT)")
            db.execute("CREATE TABLE song (md5, sha256, minbpm, maxbpm, title, path, favorite, extra)")
            db.execute("INSERT INTO song VALUES (?, NULL, 120, 120, 'title', 'private', 1, 'private')", ("a" * 32,))
            db.commit()

    def test_only_public_columns_and_own_run(self):
        original = self.source.read_bytes()
        expected = {"md5": "a" * 32, "sha256": None, "title": "title", "minbpm": 120, "maxbpm": 120}
        self.assertEqual(_join_songdata([{"md5": "a" * 32}], str(self.source))[0]["db"], expected)

        def run(args, **kwargs):
            self.assertTrue(kwargs["check"])
            if args[1] == "release":
                self.assertEqual(args[4], "songdata.db")
                copy = Path(kwargs["cwd"]) / args[4]
                self.assertNotEqual(copy, self.source)
                with closing(sqlite3.connect(copy)) as db:
                    self.assertEqual(db.execute("SELECT name FROM sqlite_master").fetchall(), [("song",)])
                    db.row_factory = sqlite3.Row
                    self.assertEqual(dict(db.execute("SELECT * FROM song").fetchone()), expected)
            return subprocess.CompletedProcess(args, 0, stdout=RUN_URL + "\n")

        self.gh.side_effect = run
        publish(self.source, REPO)
        self.assertEqual(self.source.read_bytes(), original)
        auth, create, dispatch, watch = [call.args[0] for call in self.gh.call_args_list]
        self.assertEqual(auth[:3], ["gh", "auth", "status"])
        self.assertEqual(create[:3], ["gh", "release", "create"])
        self.assertRegex(create[3], r"^songdata-\d{4}-\d{2}-\d{2}-\d{6}-\d{6}$")
        self.assertIn("--latest", create)
        self.assertEqual(dispatch[:4], ["gh", "workflow", "run", "pages.yml"])
        self.assertEqual(dispatch[dispatch.index("--ref") + 1], "main")
        self.assertIn(f"songdata_tag={create[3]}", dispatch)
        self.assertEqual(watch[:4], ["gh", "run", "watch", "50296244718"])
        self.assertIn("--exit-status", watch)
        for cmd in (create, dispatch, watch):
            self.assertIn(f"github.com/{REPO}", cmd)

    def test_bad_db_never_uploaded(self):
        with closing(sqlite3.connect(self.source)) as db:
            db.execute("UPDATE song SET md5 = 'not a hash'")
            db.commit()
        for case in ("invalid hash", "missing columns", "corrupt", "empty", "missing"):
            with self.subTest(case=case):
                if case == "missing columns":
                    with closing(sqlite3.connect(self.source)) as db:
                        db.execute("DROP TABLE song")
                elif case == "corrupt":
                    self.source.write_bytes(b"not sqlite")
                elif case == "empty":
                    self.source.write_bytes(b"")
                elif case == "missing":
                    self.source.unlink()
                with self.assertRaises((sqlite3.Error, ValueError)):
                    publish(self.source, REPO)
        self.assertTrue(all(call.args[0][1] == "auth" for call in self.gh.call_args_list))

    def test_gh_failure_stops_pipeline(self):
        for step in range(4):
            with self.subTest(step=step):
                self.gh.reset_mock()
                ok = subprocess.CompletedProcess([], 0, stdout=RUN_URL)
                self.gh.side_effect = [ok] * step + [subprocess.CalledProcessError(1, "gh")]
                with self.assertRaises(subprocess.CalledProcessError):
                    publish(self.source, REPO)
                self.assertEqual(self.gh.call_count, step + 1)

    def test_missing_dispatch_url_does_not_watch_another_run(self):
        self.gh.return_value.stdout = ""
        with self.assertRaisesRegex(ValueError, "実行 URL"):
            publish(self.source, REPO)
        self.assertEqual(self.gh.call_count, 3)
