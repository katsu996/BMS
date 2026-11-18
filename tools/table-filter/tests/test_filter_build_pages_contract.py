"""フィルタから Pages までの生成物と、DB がない場合の互換性を検証する。"""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from check_browser_rows_pages_ui import validate_browser_rows

REPO_ROOT = Path(__file__).resolve().parents[3]
BUILD_SCRIPT = REPO_ROOT / "tools" / "table-filter" / "build_pages_table.py"
PAGES_UI = REPO_ROOT / "docs" / "table" / "pages_ui_config.json"


def write_pipeline_fixture(directory: Path) -> Path:
    shared_md5 = "a" * 32
    winner_sha = "b" * 64
    unique_md5 = "c" * 32
    excluded_md5 = "d" * 32
    database = directory / "songdata.db"
    with closing(sqlite3.connect(database)) as con:
        con.execute("CREATE TABLE song (md5 TEXT, sha256 TEXT, title TEXT, minbpm INTEGER)")
        con.executemany(
            "INSERT INTO song VALUES (?, ?, ?, ?)",
            [
                (shared_md5, "1" * 64, "MD5 match", 120),
                ("2" * 32, winner_sha, "SHA match", 180),
                (unique_md5, None, "MD5 only", 120),
                (excluded_md5, None, "Excluded by SQL", None),
            ],
        )
        con.commit()

    first = [
        {"title": "Original", "md5": shared_md5, "sha256": "1" * 64, "level": "1"},
        {"title": "Unique", "md5": unique_md5, "level": "1"},
        {"title": "Excluded", "md5": excluded_md5, "level": "3"},
    ]
    second = [{"title": "Winner", "md5": shared_md5, "sha256": winner_sha, "level": "2"}]
    sources = []
    for name, rows, mapping in [("First", first, {"1": 10}), ("Second", second, {"2": 20})]:
        data_path = directory / f"{name}-data.json"
        data_path.write_text(json.dumps(rows), encoding="utf-8")
        header = directory / f"{name}.json"
        header.write_text(json.dumps({"name": name, "data_url": data_path.name}), encoding="utf-8")
        sources.append({"header_url": header.as_uri(), "short_name": name[0], "custom_level_mapping": mapping})

    config = directory / "config.json"
    config.write_text(
        json.dumps(
            {
                "output_dir": str(directory),
                "songdata_db": str(database),
                "source_tables": sources,
                "sql_where": "minbpm IS NOT NULL",
                "pages_ui_config_path": str(PAGES_UI),
            }
        ),
        encoding="utf-8",
    )
    return config


class TestFilterBuildPagesContract(unittest.TestCase):
    def run_cli(self, script: Path, config: Path) -> None:
        result = subprocess.run(
            [sys.executable, str(script), "--config", str(config)],
            cwd=REPO_ROOT,
            capture_output=True,
            encoding="utf-8",
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_two_tables_through_filter_and_pages(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            config = write_pipeline_fixture(directory)
            self.run_cli(BUILD_SCRIPT.with_name("filter_table.py"), config)
            self.run_cli(BUILD_SCRIPT, config)

            def output(name):
                return json.loads((directory / name).read_text(encoding="utf-8"))

            enriched = output("filtered_data_enriched.json")
            self.assertEqual([r["title"] for r in enriched], ["Winner", "Unique"])
            self.assertEqual(enriched[0]["source_table_names"], ["First", "Second"])
            self.assertEqual(enriched[0]["source_table_short_names"], ["F", "S"])
            self.assertEqual([r["custom_level"] for r in enriched], [20, 10])
            published = output("filtered_data.json")
            self.assertEqual([(r["title"], r["level"]) for r in published], [("Winner", "20"), ("Unique", "10")])
            self.assertNotIn("source_table_names", published[0])
            self.assertNotIn("custom_level", published[0])
            header = output("filtered_header.json")
            self.assertEqual(header["level_order"], ["10", "20"])
            self.assertEqual(header["data_url"], "filtered_data.json")

            stats = output("level_stats.json")
            self.assertEqual([(s["total_all"], s["total_filtered"]) for s in stats["sources"]], [(3, 2), (1, 1)])
            self.assertEqual(stats["merged_table"]["row_count_merged"], 2)
            self.assertEqual(
                stats["merged_table"]["custom_level_rows"],
                [
                    {"level": "10", "count": 1, "count_before_dedup": 2, "by_source": {"1": 1, "2": 0}},
                    {"level": "20", "count": 1, "count_before_dedup": 1, "by_source": {"1": 1, "2": 1}},
                ],
            )
            browser = output("browser_rows.json")
            self.assertEqual(validate_browser_rows(browser), [])
            self.assertEqual(browser["meta"]["matched_songdata"], 2)
            self.assertEqual([r["table"] for r in browser["rows"]], enriched)
            self.assertEqual([r["db"]["title"] for r in browser["rows"]], ["SHA match", "MD5 only"])

    def test_missing_or_invalid_input_still_produces_empty_pages_table(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            config = directory / "config.json"
            config.write_text(json.dumps({"output_dir": tmp, "pages_ui_config_path": str(PAGES_UI)}), encoding="utf-8")
            for label, reason in [
                ("missing", "filtered_data.json が無い（フィルタ未実行またはスキップ）"),
                ("invalid", "invalid filtered_data"),
            ]:
                with self.subTest(label=label):
                    if label == "invalid":
                        (directory / "filtered_data.json").write_text("{}", encoding="utf-8")
                    self.run_cli(BUILD_SCRIPT, config)
                    browser = json.loads((directory / "browser_rows.json").read_text(encoding="utf-8"))
                    self.assertEqual(browser["rows"], [])
                    self.assertEqual(browser["meta"]["reason"], reason)
                    self.assertEqual(validate_browser_rows(browser), [])

    def test_build_pages_then_check_browser_rows_pages_ui(self) -> None:
        if not PAGES_UI.is_file():
            self.skipTest("pages_ui_config.json が無いためスキップ")
        if not BUILD_SCRIPT.is_file():
            self.skipTest("build_pages_table.py が無いためスキップ")

        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            filtered_path = tdir / "filtered_data.json"
            # One row with valid-length hashes (no songdata.db: db column stays null).
            filtered_path.write_text(
                json.dumps(
                    [
                        {
                            "title": "contract-fixture",
                            "md5": "a" * 32,
                            "sha256": "b" * 64,
                            "level": "1",
                        }
                    ],
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            cfg_path = tdir / "filter_config.contract.json"
            cfg = {
                "output_dir": str(tdir),
                "output_data_filename": "filtered_data.json",
                "output_data_enriched_filename": "filtered_data_enriched.json",
                "browser_rows_filename": "browser_rows.json",
                "songdata_db": str(tdir / "no_such_songdata.db"),
                "pages_ui_config_path": str(PAGES_UI.resolve()),
                "sql_where": "minbpm IS NOT NULL",
                "source_tables": [
                    {
                        "header_url": "https://example.invalid/contract-header.json",
                        "display_name": "ContractFixture",
                    }
                ],
                "page_title": "Contract fixture",
            }
            cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")

            self.run_cli(BUILD_SCRIPT, cfg_path)

            out_path = tdir / "browser_rows.json"
            self.assertTrue(out_path.is_file(), "browser_rows.json was not written")
            data = json.loads(out_path.read_text(encoding="utf-8"))
            errs = validate_browser_rows(data)
            self.assertEqual(
                errs,
                [],
                "check_browser_rows_pages_ui should accept pipeline output: " + "; ".join(errs),
            )
            self.assertIsInstance(data.get("rows"), list)
            self.assertEqual(len(data["rows"]), 1)
            self.assertIsNone(data["rows"][0]["db"])


if __name__ == "__main__":
    unittest.main()
