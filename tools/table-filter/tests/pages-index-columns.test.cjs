const assert = require("node:assert/strict");
const test = require("node:test");
require("../../../docs/assets/pages-index-column-runtime.js");

const { buildColumnGroups, mergeIndexTable, restoreColumnVisibility } = globalThis.KOriginalPagesIndex;

test("a leading column still leaves room for empty table and DB groups", () => {
  const groups = buildColumnGroups(["custom_level"], [], mergeIndexTable({}), false, false);
  assert.deepEqual(groups.map(group => group.columns.map(col => [col.kind, col.widthKey])), [
    [["table", "t:custom_level"]],
    [["empty", "t:_empty"]],
    [["empty", "d:_empty"]]
  ]);
});

test("IR and Chart appear between DB and trailing columns in configured order", () => {
  const runtime = mergeIndexTable({ index_table: {
    leading_table_columns: ["level"], trailing_table_columns: ["note", "level"],
    ir_subcolumns: [{ colgroup_key: "ir:one" }, { colgroup_key: "ir:two" }],
    chart_column: { colgroup_key: "score" }
  } });
  const groups = buildColumnGroups(["note", "title", "level"], ["bpm"], runtime, true, true);
  assert.deepEqual(groups.map(group => group.columns.map(col => col.widthKey)), [
    ["t:level"], ["t:title"], ["d:bpm"], ["ir:one", "ir:two"], ["score"], ["t:note"]
  ]);
});

test("a shared URL distinguishes omitted, empty and selected columns", () => {
  const table = { level: true, title: false };
  const db = { bpm: true };
  restoreColumnVisibility(new URLSearchParams("dcols="), table, db);
  assert.deepEqual(table, { level: true, title: false });
  assert.deepEqual(db, { bpm: false });

  restoreColumnVisibility(new URLSearchParams("tcols=&dcols=bpm"), table, db);
  assert.deepEqual(table, { level: false, title: false });
  assert.deepEqual(db, { bpm: true });

  restoreColumnVisibility(new URLSearchParams("tcols=title,unknown"), table, db);
  assert.deepEqual(table, { level: false, title: true });
  assert.deepEqual(db, { bpm: true });
});
