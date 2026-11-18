"""元表ごとの独自レベルを適用し、出典と集計用の元行を保持しながら譜面を統合する。"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Mapping, MutableMapping

from _level_normalizer import level_to_float, level_to_lookup_keys
from beatoraja_rows import validate_json_field_name
from source_tables import SourceTable


def _row_dedupe_key(row: Mapping[str, Any]) -> str | None:
    """譜面の重複除去キー。beatoraja は md5 で同一譜面を扱うため、md5 があれば常に md5 を使う。"""
    md5 = row.get("md5")
    if md5:
        m = str(md5).strip().lower()
        if re.fullmatch(r"[0-9a-f]{32}", m):
            return "md5:" + m
    sha = row.get("sha256")
    if sha:
        s = str(sha).strip().lower()
        if re.fullmatch(r"[0-9a-f]{64}", s):
            return "sha256:" + s
    return None


def _custom_level_numeric(row: Mapping[str, Any], custom_level_field: str) -> float | None:
    return level_to_float(row.get(custom_level_field))


def _should_replace_merged_row_by_custom_level(
    prev: Mapping[str, Any],
    new_row: Mapping[str, Any],
    custom_level_field: str,
) -> bool:
    prev_cl = _custom_level_numeric(prev, custom_level_field)
    new_cl = _custom_level_numeric(new_row, custom_level_field)
    if new_cl is None:
        return False
    if prev_cl is None:
        return True
    return new_cl > prev_cl


def _replace_merged_row_keep_source_metadata(
    prev: MutableMapping[str, Any],
    new_row: Mapping[str, Any],
) -> None:
    names = list(prev.get("source_table_names") or [])
    shorts = list(prev.get("source_table_short_names") or [])
    prev.clear()
    prev.update(dict(new_row))
    prev["source_table_names"] = names
    prev["source_table_short_names"] = shorts


def _apply_custom_level(row: MutableMapping[str, Any], level_map: Mapping[str, Any], cfg: Mapping[str, Any]) -> None:
    if not level_map:
        return

    out_key = str(cfg.get("custom_level_field") or "custom_level").strip() or "custom_level"
    src_key = str(cfg.get("custom_level_source_key") or "level").strip() or "level"
    validate_json_field_name(out_key, "custom_level_field")
    validate_json_field_name(src_key, "custom_level_source_key")

    raw_lvl = row.get(src_key)
    for lk in level_to_lookup_keys(raw_lvl):
        if lk in level_map:
            row[out_key] = level_map[lk]
            return

    fallback = str(cfg.get("custom_level_unmapped") or "omit").strip().lower()
    if fallback in ("source", "original"):
        row[out_key] = raw_lvl
    elif fallback == "null":
        row[out_key] = None


@dataclass
class MergedCharts:
    rows: list[dict[str, Any]] = field(default_factory=list)
    before_dedup: list[dict[str, Any]] = field(default_factory=list)
    _by_key: dict[str, dict[str, Any]] = field(default_factory=dict)

    def add_source(
        self, charts: list[dict[str, Any]], source: SourceTable, display_name: str, cfg: Mapping[str, Any]
    ) -> None:
        custom_field = str(cfg.get("custom_level_field") or "custom_level").strip() or "custom_level"
        for chart in charts:
            key = _row_dedupe_key(chart)
            row = dict(chart)
            _apply_custom_level(row, source.level_map, cfg)
            source_row = {
                **row,
                "source_table_index": source.index,
                "source_table_names": [display_name],
                "source_table_short_names": [source.short_name] if source.short_name else [],
            }
            self.before_dedup.append(source_row)

            if key is not None and key in self._by_key:
                previous = self._by_key[key]
                names = previous["source_table_names"]
                shorts = previous["source_table_short_names"]
                if display_name not in names:
                    previous["source_table_names"] = [*names, display_name]
                if source.short_name and source.short_name not in shorts:
                    previous["source_table_short_names"] = [*shorts, source.short_name]
                if _should_replace_merged_row_by_custom_level(previous, row, custom_field):
                    _replace_merged_row_keep_source_metadata(previous, row)
                continue

            merged_row = {
                **source_row,
                "source_table_register_url": source.register_url,
                "source_header_json_url": source.header_url,
            }
            if key is not None:
                self._by_key[key] = merged_row
            self.rows.append(merged_row)
