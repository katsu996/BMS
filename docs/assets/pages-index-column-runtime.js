/**
 * 列順・ラベル・IR/Chart リンクなど index 表のランタイム設定。
 * 既定値は `docs/table/pages_ui_config.json` の `index_table` と同期すること（古い browser_rows 用のフォールバック）。
 */
(function (global) {
  "use strict";

  var DEFAULT_INDEX_TABLE = {
    table_column_order: [
      "custom_level",
      "id",
      "source_table_index",
      "source_table_short_names",
      "source_table_names",
      "title",
      "note",
      "comment",
      "artist",
      "level",
      "md5",
      "sha256"
    ],
    trailing_table_columns: [],
    leading_table_columns: ["custom_level"],
    db_column_order: [
      "title",
      "subtitle",
      "subartist",
      "artist",
      "genre",
      "path",
      "bpm",
      "minbpm",
      "maxbpm",
      "notes",
      "length",
      "level",
      "difficulty",
      "md5",
      "sha256",
      "folder",
      "preview",
      "banner",
      "stagefile",
      "backbmp",
      "tag",
      "parent",
      "mode",
      "judge",
      "feature",
      "content",
      "date",
      "adddate",
      "favorite",
      "charthash"
    ],
    table_clamp_keys: ["title", "note"],
    column_labels: {
      id: "表 ID",
      source_table_index: "出自表（番号）",
      source_table_short_names: "シンボル",
      source_table_names: "出自（フル）",
      md5: "MD5",
      sha256: "SHA256",
      title: "表タイトル",
      artist: "表アーティスト",
      note: "表メモ",
      comment: "表コメント",
      level: "表レベル",
      custom_level: "独自レベル",
      url: "リンク",
      url_diff: "差分URL",
      subtitle: "サブタイトル",
      genre: "ジャンル",
      subartist: "サブアーティスト",
      folder: "フォルダID",
      difficulty: "difficulty",
      bpm: "BPM",
      maxbpm: "max BPM",
      minbpm: "min BPM",
      length: "長さ(秒?)",
      notes: "ノーツ数",
      charthash: "charthash",
      date: "ファイル日時"
    },
    column_hidden_fallback: {
      id: true,
      source_table_index: true,
      source_table_names: true,
      path: true,
      preview: true,
      banner: true,
      stagefile: true,
      backbmp: true,
      tag: true,
      parent: true,
      mode: true,
      judge: true,
      feature: true,
      content: true,
      comment: true,
      favorite: true,
      adddate: true,
      url: true,
      url_diff: true,
      source_header_json_url: true,
      source_table_register_url: true,
      folder: true
    },
    group_labels: {
      leading: "独自レベル",
      table: "元難易度表の列",
      db: "楽曲情報の列",
      ir: "IR",
      chart: "Chart",
      trailing: "末尾の表列"
    },
    ir_subcolumns: [
      {
        colgroup_key: "ir:lr2ir",
        header: "LR2IR",
        hash_kind: "md5",
        href_template: "http://www.dream-pro.info/~lavalse/LR2IR/search.cgi?mode=ranking&bmsmd5={value}"
      },
      {
        colgroup_key: "ir:minir",
        header: "MinIR",
        hash_kind: "sha256",
        href_template: "https://www.gaftalk.com/minir/#/viewer/song/{value}/0"
      },
      {
        colgroup_key: "ir:mocha",
        header: "Mocha",
        hash_kind: "sha256",
        href_template: "https://mocha-repository.info/song.php?sha256={value}"
      }
    ],
    chart_column: {
      colgroup_key: "chart",
      header: "Chart",
      link_label: "Chart",
      hash_kind: "md5",
      href_template: "https://bms-score-viewer.pages.dev/view?md5={value}"
    }
  };

  function shallowCopy(obj) {
    var out = {};
    if (obj && typeof obj === "object") {
      var ks = Object.keys(obj);
      for (var i = 0; i < ks.length; i++) out[ks[i]] = obj[ks[i]];
    }
    return out;
  }

  /**
   * @param {Record<string, unknown>} pagesUi meta.pages_ui
   */
  function mergeIndexTable(pagesUi) {
    var def = DEFAULT_INDEX_TABLE;
    var it =
      pagesUi && pagesUi.index_table && typeof pagesUi.index_table === "object" ? pagesUi.index_table : {};
    var tableOrder = Array.isArray(it.table_column_order) && it.table_column_order.length
      ? it.table_column_order.slice()
      : def.table_column_order.slice();
    var trailOrder =
      Array.isArray(it.trailing_table_columns) && it.trailing_table_columns.length
        ? it.trailing_table_columns.slice()
        : def.trailing_table_columns
          ? def.trailing_table_columns.slice()
          : [];
    var leadOrder =
      Array.isArray(it.leading_table_columns) && it.leading_table_columns.length
        ? it.leading_table_columns.slice()
        : def.leading_table_columns.slice();
    var dbOrder = Array.isArray(it.db_column_order) && it.db_column_order.length
      ? it.db_column_order.slice()
      : def.db_column_order.slice();
    var labels = Object.assign({}, def.column_labels, shallowCopy(it.column_labels));
    var clampKeys = Array.isArray(it.table_clamp_keys) && it.table_clamp_keys.length
      ? it.table_clamp_keys.slice()
      : def.table_clamp_keys.slice();
    var hiddenFb = Object.assign({}, def.column_hidden_fallback, shallowCopy(it.column_hidden_fallback));
    var groupLabels = Object.assign({}, def.group_labels, shallowCopy(it.group_labels));
    var irSubs =
      Array.isArray(it.ir_subcolumns) && it.ir_subcolumns.length
        ? it.ir_subcolumns.map(function (c) {
            return shallowCopy(c);
          })
        : def.ir_subcolumns.map(function (c) {
            return shallowCopy(c);
          });
    var chartCol = Object.assign({}, def.chart_column, shallowCopy(it.chart_column));
    return {
      table_column_order: tableOrder,
      trailing_table_columns: trailOrder,
      leading_table_columns: leadOrder,
      db_column_order: dbOrder,
      column_labels: labels,
      table_clamp_keys: clampKeys,
      column_hidden_fallback: hiddenFb,
      group_labels: groupLabels,
      ir_subcolumns: irSubs,
      chart_column: chartCol
    };
  }

  function isTableClampKey(k, runtime) {
    return runtime.table_clamp_keys.indexOf(k) >= 0;
  }

  function tableColTitle(k, runtime) {
    return runtime.column_labels[k] || String(k);
  }

  function splitLeadingMainTrailTableKeys(vTKeys, runtime) {
    var leadOrder = Array.isArray(runtime.leading_table_columns) ? runtime.leading_table_columns : [];
    var leadSet = new Set(leadOrder);
    var lead = [];
    for (var li = 0; li < leadOrder.length; li++) {
      var lk = leadOrder[li];
      if (vTKeys.indexOf(lk) >= 0) lead.push(lk);
    }
    var trailOrder = Array.isArray(runtime.trailing_table_columns) ? runtime.trailing_table_columns : [];
    var trailSet = new Set(trailOrder);
    var trail = trailOrder.filter(function (k) {
      return vTKeys.indexOf(k) >= 0 && !leadSet.has(k);
    });
    var main = [];
    for (var si = 0; si < vTKeys.length; si++) {
      var k2 = vTKeys[si];
      if (leadSet.has(k2)) continue;
      if (trailSet.has(k2)) continue;
      main.push(k2);
    }
    return { lead: lead, main: main, trail: trail };
  }

  function restoreColumnVisibility(params, tableVisibility, dbVisibility) {
    function restore(name, visibility) {
      if (!params.has(name)) return;
      var selected = new Set(params.get(name).split(",").map(function (key) { return key.trim(); }).filter(Boolean));
      Object.keys(visibility).forEach(function (key) {
        visibility[key] = selected.has(key);
      });
    }
    restore("tcols", tableVisibility);
    restore("dcols", dbVisibility);
  }

  function buildColumnGroups(tableKeys, dbKeys, runtime, showIr, showChart) {
    var parts = splitLeadingMainTrailTableKeys(tableKeys, runtime);
    var labels = runtime.group_labels;
    function tableColumn(key) {
      return { kind: "table", key: key, widthKey: "t:" + key, title: tableColTitle(key, runtime) };
    }
    var main = parts.main.map(tableColumn);
    var db = dbKeys.map(function (key) {
      return { kind: "db", key: key, widthKey: "d:" + key, title: tableColTitle(key, runtime) };
    });
    if (!main.length) main.push({ kind: "empty", widthKey: "t:_empty", title: "（表データなし）" });
    if (!db.length) db.push({ kind: "empty", widthKey: "d:_empty", title: "（DB列なし）" });

    var ir = showIr ? runtime.ir_subcolumns.map(function (col, index) {
      return {
        kind: "ir", config: col, widthKey: String(col.colgroup_key || "ir:" + index),
        title: col.header || col.colgroup_key || "—"
      };
    }) : [];
    var chart = runtime.chart_column;
    return [
      { className: "group-lead", title: labels.leading, columns: parts.lead.map(tableColumn) },
      { className: "group-t", title: labels.table, columns: main },
      { className: "group-d", title: labels.db, columns: db },
      { className: "group-ir", title: labels.ir, columns: ir },
      { className: "group-chart", title: labels.chart, columns: showChart ? [
        { kind: "chart", widthKey: String(chart.colgroup_key || "chart"), title: chart.header || "Chart" }
      ] : [] },
      { className: "group-trail", title: labels.trailing, columns: parts.trail.map(tableColumn) }
    ].filter(function (group) { return group.columns.length > 0; });
  }

  global.KOriginalPagesIndex = {
    DEFAULT_INDEX_TABLE: DEFAULT_INDEX_TABLE,
    mergeIndexTable: mergeIndexTable,
    buildColumnGroups: buildColumnGroups,
    restoreColumnVisibility: restoreColumnVisibility,
    splitLeadingMainTrailTableKeys: splitLeadingMainTrailTableKeys,
    isTableClampKey: isTableClampKey,
    tableColTitle: tableColTitle,
    dbColTitle: tableColTitle
  };
})(typeof window !== "undefined" ? window : globalThis);
