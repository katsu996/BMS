#!/usr/bin/env python3
"""
songdata.db の song テーブルに対する WHERE 断片で許可ハッシュ集合を作り、
難易度表のヘッダー JSON / データ JSON を突き合わせてフィルタした結果を docs に書き出す。

処理の分割先: http_fetch / sql_where_guard / chart_merge / beatoraja_rows / level_stats。
beatoraja の songdata.db（テーブル song）を想定。実行は GitHub Actions でもローカルでも可（標準ライブラリのみ）。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
from typing import Any, Mapping, MutableMapping
from urllib.parse import quote, urljoin

from _io_helpers import save_json
from beatoraja_rows import (
    apply_beatoraja_custom_level_to_level,
    normalize_beatoraja_chart_row,
    row_passes_beatoraja_strict_decoder,
    sanitize_chart_row_for_beatoraja,
    sanitize_header_for_beatoraja,
    strip_keys_cfg,
    sync_header_level_order_from_beatoraja_rows,
)
from chart_merge import MergedCharts
from http_fetch import fetch_bytes
from level_stats import build_merged_custom_level_rows, build_source_level_stats
from source_tables import (
    SourceTable,
    effective_custom_level_maps,
    extract_source_table_entries,
    load_resolved_filter_config,
    normalize_level_map,
    normalize_source_tables,
    uses_explicit_source_table_objects,
)
from sql_where_guard import die as _die
from sql_where_guard import resolve_sql_where, validate_sql_where

DEFAULT_CONFIG = "tools/table-filter/config/filter_config.json"


def _json_from_http_body(raw: bytes, *, kind: str, url: str) -> Any:
    """GET 本文を JSON として読む。HTML や壊れた JSON のときは分かりやすく終了する。"""
    text = raw.decode("utf-8", errors="replace").lstrip("\ufeff \t\r\n")
    if text.startswith("<"):
        _die(f"{kind} の取得結果が HTML です（JSON ではありません）。 Cloudflare や URL 誤りの可能性があります: {url}")
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        preview = text[:200].replace("\n", " ")
        _die(f"{kind} の JSON 解析に失敗しました: {url}\n  先頭: {preview!r}\n  {exc}")


def _resolve_bmstable_header_url(page_or_json_url: str) -> str:
    """
    ヘッダー JSON の URL を返す。

    - ``*.json`` はそのまま（1 回目の GET は main 側で行う）。
    - それ以外（``*.html`` やディレクトリ URL など）は 1 回 GET し、
      HTML なら ``<meta name="bmstable">`` からヘッダー相対 URL を解決する。
      JSON 本文なら（拡張子なしの直リンク想定）同じ URL を返す。
    """
    u = page_or_json_url.strip()
    low = u.lower()
    if low.endswith(".json"):
        return u

    raw = fetch_bytes(u).decode("utf-8", errors="replace")
    stripped = raw.lstrip("\ufeff \t\r\n")
    if stripped.startswith("<"):
        m = re.search(
            r'<meta\s+name=["\']bmstable["\']\s+content=["\']([^"\']+)["\']',
            stripped,
            re.IGNORECASE,
        )
        if not m:
            m = re.search(
                r'<meta\s+content=["\']([^"\']+)["\']\s+name=["\']bmstable["\']',
                stripped,
                re.IGNORECASE,
            )
        if not m:
            _die(f"HTML から bmstable の meta が取得できません: {u}")
        rel = m.group(1).strip()
        return urljoin(u, rel)

    try:
        json.loads(stripped)
    except json.JSONDecodeError as exc:
        preview = stripped[:160].replace("\n", " ")
        _die(
            "ヘッダー URL が JSON として解釈できず、HTML（bmstable）でもありません。"
            f" Cloudflare 等でブロックされている可能性があります: {u}\n"
            f"  先頭: {preview!r}  エラー: {exc}"
        )
    return u


def _header_display_name(header_obj: Mapping[str, Any], index: int) -> str:
    for key in ("name", "Name", "title", "Title"):
        v = header_obj.get(key)
        if v is not None:
            s = str(v).strip()
            if s:
                return s
    return f"表 {index}"


def _fetch_source_table(
    header_url: str, data_url_override: str, *, timeout: float, retries: int, backoff_seconds: float
) -> tuple[dict[str, Any], list[Any]]:
    def fetch_json(url: str, kind: str) -> Any:
        raw = fetch_bytes(url, timeout=timeout, retries=retries, backoff_seconds=backoff_seconds)
        return _json_from_http_body(raw, kind=kind, url=url)

    header = fetch_json(header_url, "ヘッダー")
    if not isinstance(header, dict):
        _die(f"ヘッダー JSON のトップレベルはオブジェクトである必要があります: {header_url}")
    data_ref = data_url_override or str(header.get("data_url") or "").strip()
    if not data_ref:
        _die(f"データ JSON の URL が取得できません: {header_url}")
    data_url = data_ref if re.match(r"^https?://", data_ref, re.IGNORECASE) else urljoin(header_url, data_ref)
    data = fetch_json(data_url, "データ")
    if not isinstance(data, list):
        _die(f"データ JSON のトップレベルは配列である必要があります: {data_url}")
    return header, data


def _merge_course_parts(parts: list[Any]) -> Any:
    merged: list[Any] = []
    for p in parts:
        if p is None:
            continue
        if isinstance(p, list):
            merged.extend(p)
        else:
            merged.append(p)
    return merged if merged else None


def _query_allowed_hashes(db_path: str, sql_where: str) -> tuple[set[str], set[str]]:
    validate_sql_where(sql_where)
    md5s: set[str] = set()
    sha256s: set[str] = set()
    sql = f"SELECT DISTINCT md5, sha256 FROM song WHERE ({sql_where})"
    con = sqlite3.connect(f"file:{quote(db_path)}?mode=ro", uri=True)
    try:
        cur = con.cursor()
        cur.execute(sql)
        for row in cur.fetchall():
            raw_md5, raw_sha = row[0], row[1]
            if raw_md5:
                m = str(raw_md5).strip().lower()
                if re.fullmatch(r"[0-9a-f]{32}", m):
                    md5s.add(m)
            if raw_sha:
                s = str(raw_sha).strip().lower()
                if re.fullmatch(r"[0-9a-f]{64}", s):
                    sha256s.add(s)
    finally:
        con.close()
    return md5s, sha256s


def _chart_row_allowed(row: Mapping[str, Any], md5s: set[str], sha256s: set[str]) -> bool:
    sha = row.get("sha256")
    md5 = row.get("md5")
    if sha:
        s = str(sha).strip().lower()
        if re.fullmatch(r"[0-9a-f]{64}", s) and s in sha256s:
            return True
    if md5:
        m = str(md5).strip().lower()
        if re.fullmatch(r"[0-9a-f]{32}", m) and m in md5s:
            return True
    return False


def _filter_data_array(data: list[Any], md5s: set[str], sha256s: set[str]) -> list[dict[str, Any]]:
    return [row for row in data if isinstance(row, dict) and _chart_row_allowed(row, md5s, sha256s)]


def _filter_course_object(
    obj: MutableMapping[str, Any], md5s: set[str], sha256s: set[str]
) -> MutableMapping[str, Any] | None:
    charts = obj.get("charts")
    if not isinstance(charts, list):
        return obj
    kept = [c for c in charts if isinstance(c, dict) and _chart_row_allowed(c, md5s, sha256s)]
    if not kept:
        return None
    new_obj = dict(obj)
    new_obj["charts"] = kept
    return new_obj


def _filter_course_structure(course: Any, md5s: set[str], sha256s: set[str]) -> Any:
    if isinstance(course, list):
        out: list[Any] = []
        for item in course:
            if isinstance(item, list):
                inner: list[Any] = []
                for sub in item:
                    if isinstance(sub, dict) and "charts" in sub:
                        fo = _filter_course_object(sub, md5s, sha256s)
                        if fo is not None:
                            inner.append(fo)
                    else:
                        inner.append(sub)
                if inner:
                    out.append(inner)
            elif isinstance(item, dict) and "charts" in item:
                fo = _filter_course_object(item, md5s, sha256s)
                if fo is not None:
                    out.append(fo)
            else:
                out.append(item)
        return out
    return course


def _empty_rows_policy_fail(cfg: Mapping[str, Any], *, in_ci: bool = False) -> bool:
    raw = str(cfg.get("beatoraja_empty_rows_policy", "fail")).strip().lower()
    if raw in ("fail", "error", "true", "1", "yes", "on"):
        return True
    if raw in ("warn", "warning", "allow", "ignore", "skip", "0", "false", "no", "off"):
        return False
    if raw == "auto":
        return in_ci
    print(f"警告: 不明な beatoraja_empty_rows_policy: {raw!r}（fail とみなします）", file=sys.stderr)
    return True


def _build_beatoraja_rows(
    filtered_data: list[dict[str, Any]], cfg: Mapping[str, Any]
) -> tuple[list[dict[str, Any]], int]:
    strip_keys = strip_keys_cfg(cfg)
    beatoraja_rows: list[dict[str, Any]] = []
    dropped = 0
    for r in filtered_data:
        clean = sanitize_chart_row_for_beatoraja(r, strip_keys)
        apply_beatoraja_custom_level_to_level(clean, cfg)
        normalize_beatoraja_chart_row(clean)
        if row_passes_beatoraja_strict_decoder(clean):
            beatoraja_rows.append(clean)
        else:
            dropped += 1
    return beatoraja_rows, dropped


def _write_outputs(
    cfg: Mapping[str, Any],
    *,
    filtered_data: list[dict[str, Any]],
    pre_dedup_rows: list[dict[str, Any]],
    new_header: dict[str, Any],
    per_source_level_stats: list[dict[str, Any]],
    level_field: str,
    sql_where: str,
    use_relative_data_url: bool,
    site_base: str,
    in_ci: bool = False,
) -> None:
    out_dir = cfg.get("output_dir", "docs/table")
    data_name = cfg.get("output_data_filename", "filtered_data.json")
    header_name = cfg.get("output_header_filename", "filtered_header.json")
    enriched_name = (
        str(cfg.get("output_data_enriched_filename") or "filtered_data_enriched.json").strip()
        or "filtered_data_enriched.json"
    )
    stats_name = str(cfg.get("output_level_stats_filename") or "level_stats.json").strip() or "level_stats.json"
    data_path = os.path.join(out_dir, data_name)
    header_path = os.path.join(out_dir, header_name)
    enriched_path = os.path.join(out_dir, enriched_name)
    stats_path = os.path.join(out_dir, stats_name)
    all_paths = [data_path, header_path, enriched_path, stats_path]
    seen = set()
    for p in all_paths:
        if p in seen:
            _die(f"出力ファイル名が重複しています: {p}")
        seen.add(p)
    os.makedirs(out_dir, exist_ok=True)

    if use_relative_data_url:
        new_header["data_url"] = os.path.basename(data_name)
    else:
        new_header["data_url"] = f"{site_base}/{data_name}"

    sanitize_header_for_beatoraja(new_header, cfg)

    save_json(enriched_path, filtered_data)

    beatoraja_rows, dropped = _build_beatoraja_rows(filtered_data, cfg)

    if dropped:
        print(
            f"警告: beatoraja 厳格デコードに合わない行を {dropped} 件スキップしました",
            f"（{enriched_name} には残します）。",
            file=sys.stderr,
        )

    cl_field_merged = str(cfg.get("custom_level_field") or "custom_level").strip() or "custom_level"
    merged_source_columns, merged_custom_level_rows = build_merged_custom_level_rows(
        filtered_data,
        custom_level_field=cl_field_merged,
        source_stats=per_source_level_stats,
        rows_before_dedup=pre_dedup_rows,
    )

    if not beatoraja_rows:
        print(
            "エラー: beatoraja 向けデータ行が 0 件です。"
            " 本体は TableData.validate() で失敗し「難易度表の値が不正です」になります。"
            " songdata.db を更新するか sql_where を見直し、"
            " 元表とハッシュが交差する行が少なくとも 1 件残るようにしてください。",
            file=sys.stderr,
        )
        if in_ci:
            print("::error title=難易度表フィルタ::beatoraja 向けデータ行が 0 件です", file=sys.stderr)
    else:
        sync_header_level_order_from_beatoraja_rows(new_header, beatoraja_rows)

    policy_fail = _empty_rows_policy_fail(cfg, in_ci=in_ci)
    if not beatoraja_rows and policy_fail:
        raise SystemExit(1)

    save_json(data_path, beatoraja_rows)
    save_json(header_path, new_header)
    stats_payload: dict[str, Any] = {
        "version": 2,
        "level_field": level_field,
        "sql_where": sql_where,
        "sources": per_source_level_stats,
        "merged_table": {
            "title": "当難易度表（統合・重複除去後）",
            "row_count_merged": len(filtered_data),
            "row_count_beatoraja": len(beatoraja_rows),
            "dropped_strict_decode": dropped,
            "custom_level_field": cl_field_merged,
            "source_columns": merged_source_columns,
            "custom_level_rows": merged_custom_level_rows,
        },
    }
    save_json(stats_path, stats_payload)
    print(f"書き出し: {stats_path}")
    if use_relative_data_url:
        table_url_hint = (
            f"Table URL にはヘッダー JSON（例: …/table/{header_name}）を登録してください。"
            f" data_url はヘッダー URL からの相対パス: {new_header.get('data_url')!r}"
        )
    else:
        table_url_hint = f"公開用 Table URL 候補: {site_base}/{header_name}"
    print(
        f"書き出し: {enriched_path}（Pages 用・拡張列あり）\n"
        f"書き出し: {data_path}（beatoraja 用・拡張列除去）\n"
        f"書き出し: {header_path}\n{table_url_hint}"
    )


def _resolve_config_pipeline(
    cfg_path: str,
    *,
    in_ci: bool = False,
    env_site_base_url: str = "",
    env_allow_missing_songdata: bool = False,
) -> dict[str, Any]:
    if not os.path.isfile(cfg_path):
        print(f"設定ファイルが無いためスキップします: {cfg_path}", file=sys.stderr)
        raise SystemExit(0)

    cfg = load_resolved_filter_config(cfg_path)
    if not cfg.get("enabled", True):
        print("filter_config の enabled が false のためスキップします。", file=sys.stderr)
        raise SystemExit(0)

    header_urls_cfg, disp_cfg, short_cfg = normalize_source_tables(cfg)
    if not header_urls_cfg:
        print(
            "source_tables が空、または source_header_urls / source_header_url が",
            "空のためスキップします（難易度表フィルタは行いません）。",
            file=sys.stderr,
        )
        raise SystemExit(0)

    resolved_json_urls = [_resolve_bmstable_header_url(u) for u in header_urls_cfg]
    uses_source_tables_objects = uses_explicit_source_table_objects(cfg)
    level_maps = effective_custom_level_maps(cfg)
    n_src = len(resolved_json_urls)
    legacy_maps = cfg.get("custom_level_mapping")
    if isinstance(legacy_maps, list) and legacy_maps and n_src:
        if len(legacy_maps) < n_src:
            print(
                "警告: custom_level_mapping（トップレベル配列）の要素数が元ヘッダー数より少ないです",
                "（足りないインデックスはマップ無し）。",
                file=sys.stderr,
            )
        if len(legacy_maps) > n_src:
            print(
                "警告: custom_level_mapping（トップレベル配列）の要素数が元ヘッダー数より",
                "多いです（余った要素は無視されます）。",
                file=sys.stderr,
            )
    entries = extract_source_table_entries(cfg)
    has_embedded = any(
        isinstance(e.get("custom_level_mapping"), dict) and bool(normalize_level_map(e.get("custom_level_mapping")))
        for e in entries
    )
    if (
        has_embedded
        and isinstance(legacy_maps, list)
        and any(isinstance(x, dict) and bool(normalize_level_map(x)) for x in legacy_maps)
    ):
        print(
            "注意: 各ソースの custom_level_mapping を優先します（トップレベル custom_level_mapping は、"
            "エントリ側が空のインデックスのフォールバックのみ）。",
            file=sys.stderr,
        )

    if not uses_source_tables_objects:
        disp_warn = cfg.get("source_table_display_names")
        if isinstance(disp_warn, list) and disp_warn and resolved_json_urls:
            if len(disp_warn) < len(resolved_json_urls):
                print(
                    "警告: source_table_display_names の要素数が元ヘッダー数より少ないです",
                    "（足りない分はヘッダー名にフォールバック）。",
                    file=sys.stderr,
                )
            if len(disp_warn) > len(resolved_json_urls):
                print(
                    "警告: source_table_display_names の要素数が元ヘッダー数より",
                    "多いです（余った要素は無視されます）。",
                    file=sys.stderr,
                )

        short_warn = cfg.get("source_table_short_names")
        if isinstance(short_warn, list) and short_warn and resolved_json_urls:
            if len(short_warn) < len(resolved_json_urls):
                print(
                    "警告: source_table_short_names の要素数が元ヘッダー数より少ないです（足りない分は略称なし）。",
                    file=sys.stderr,
                )
            if len(short_warn) > len(resolved_json_urls):
                print(
                    "警告: source_table_short_names の要素数が元ヘッダー数より多いです（余った要素は無視されます）。",
                    file=sys.stderr,
                )

    use_relative_data_url = cfg.get("use_relative_data_url", True)
    if not isinstance(use_relative_data_url, bool):
        use_relative_data_url = str(use_relative_data_url).strip().lower() in (
            "1",
            "true",
            "yes",
            "on",
        )

    site_base = (cfg.get("site_base_url") or env_site_base_url or "").strip().rstrip("/")
    if not use_relative_data_url and not site_base:
        _die(
            "use_relative_data_url が false のときは site_base_url（設定）または "
            "環境変数 SITE_BASE_URL が必要です（data_url を絶対 URL で書くため）。"
        )

    songdata = cfg.get("songdata_db", "songdata.db")
    if not os.path.isfile(songdata):
        skip_no_db = cfg.get("skip_if_no_songdata", True)
        if not isinstance(skip_no_db, bool):
            skip_no_db = str(skip_no_db).strip().lower() in ("1", "true", "yes", "on")
        if in_ci and not env_allow_missing_songdata:
            _die(
                f"songdata.db が見つかりません（GitHub Actions）: {songdata}\n"
                "このリポジトリでは生成 JSON が Git 管理外のため、フィルタをスキップすると表が空のまま公開されます。\n"
                "対処: 同一リポジトリの GitHub Release のうち **Latest** として公開されているものに、"
                "アセット名 **songdata.db** を添付してください",
                "（.github/workflows/pages.yml がチェックアウト直後に取得）。\n"
                "手順: docs/github-releases-songdata.md\n"
                "意図的に DB 無しで続行する場合のみ、",
                "ワークフローに FILTER_CI_ALLOW_MISSING_SONGDATA=1 を設定してください。",
            )
        if skip_no_db:
            print(f"songdata.db が無いためスキップします: {songdata}", file=sys.stderr)
            raise SystemExit(0)
        _die(f"songdata.db が見つかりません: {songdata}")

    sql_where = resolve_sql_where(cfg)

    return {
        "cfg": cfg,
        "sources": [
            SourceTable(i, register, header, display, short, mapping)
            for i, (register, header, display, short, mapping) in enumerate(
                zip(header_urls_cfg, resolved_json_urls, disp_cfg, short_cfg, level_maps, strict=True), start=1
            )
        ],
        "use_relative_data_url": use_relative_data_url,
        "site_base": site_base,
        "songdata": songdata,
        "sql_where": sql_where,
    }


def main() -> None:
    in_ci = os.environ.get("GITHUB_ACTIONS") == "true"
    env_site_base = os.environ.get("SITE_BASE_URL", "")
    env_allow_missing = os.environ.get("FILTER_CI_ALLOW_MISSING_SONGDATA", "").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )

    ap = argparse.ArgumentParser(description="songdata.db と難易度表 JSON を突き合わせてフィルタする")
    ap.add_argument("--config", default=os.environ.get("FILTER_CONFIG", DEFAULT_CONFIG), help="設定 JSON のパス")
    args = ap.parse_args()

    ctx = _resolve_config_pipeline(
        args.config, in_ci=in_ci, env_site_base_url=env_site_base, env_allow_missing_songdata=env_allow_missing
    )

    cfg = ctx["cfg"]
    md5s, sha256s = _query_allowed_hashes(ctx["songdata"], ctx["sql_where"])
    print(f"許可ハッシュ数: md5={len(md5s)}, sha256={len(sha256s)} (WHERE {ctx['sql_where']!r})")

    sources: list[SourceTable] = ctx["sources"]
    merged = MergedCharts()
    base_header: dict[str, Any] | None = None
    course_parts: list[Any] = []
    total_in = 0
    total_filtered = 0
    level_field = str(cfg.get("custom_level_source_key") or "level").strip() or "level"
    per_source_level_stats: list[dict[str, Any]] = []

    data_url_override = (cfg.get("source_data_url") or "").strip()
    if data_url_override and len(sources) > 1:
        data_url_override = ""
        print(
            "警告: 複数ヘッダー指定時は各ヘッダーの data_url を使います（source_data_url は無視）。",
            file=sys.stderr,
        )

    fetch_timeout = float(cfg.get("http_fetch_timeout_seconds") or 120.0)
    fetch_retries = int(cfg.get("http_fetch_retries") or 3)
    fetch_backoff = float(cfg.get("http_fetch_backoff_seconds") or 2.0)

    for source in sources:
        header_obj, data = _fetch_source_table(
            source.header_url,
            data_url_override,
            timeout=fetch_timeout,
            retries=fetch_retries,
            backoff_seconds=fetch_backoff,
        )
        if base_header is None:
            base_header = dict(header_obj)
        display_name = source.display_name or _header_display_name(header_obj, source.index)
        filtered = _filter_data_array(data, md5s, sha256s)
        total_in += len(data)
        total_filtered += len(filtered)
        print(f"[{source.index}/{len(sources)}] {source.header_url} データ: {len(data)} -> {len(filtered)}")

        per_source_level_stats.append(
            build_source_level_stats(
                data,
                filtered,
                level_field=level_field,
                index=source.index,
                display_name=display_name,
                short_name=source.short_name,
            )
        )
        merged.add_source(filtered, source, display_name, cfg)
        if "course" in header_obj:
            course_parts.append(_filter_course_structure(header_obj["course"], md5s, sha256s))

    if base_header is None:
        _die("ヘッダーを 1 件も読み込めませんでした。")

    new_header: dict[str, Any] = dict(base_header)
    merged_course = _merge_course_parts(course_parts)
    if merged_course is not None:
        new_header["course"] = merged_course
    else:
        new_header.pop("course", None)

    print(
        f"データ行（全ソース合算・重複除去後）: 入力 {total_in} 行、",
        f"条件通過 {total_filtered}、ユニーク {len(merged.rows)}",
    )

    _write_outputs(
        cfg,
        filtered_data=merged.rows,
        pre_dedup_rows=merged.before_dedup,
        new_header=new_header,
        per_source_level_stats=per_source_level_stats,
        level_field=level_field,
        sql_where=ctx["sql_where"],
        use_relative_data_url=ctx["use_relative_data_url"],
        site_base=ctx["site_base"],
        in_ci=in_ci,
    )


if __name__ == "__main__":
    main()
