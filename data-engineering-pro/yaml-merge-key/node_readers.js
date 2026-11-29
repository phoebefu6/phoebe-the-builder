// Four JavaScript YAML readers on one document from stdin. Prints JSON {reader: {ok, value | error, shared}}.
// `shared`: after loading, set p.db.host = "X" and report whether q.db.host changed too (an alias that is one object).
const src = require("fs").readFileSync(0, "utf8");
const jy = require("js-yaml");
const Y = require("yaml");
const readers = {
  "js-yaml load": () => jy.load(src),
  "yaml parse": () => Y.parse(src),
  "yaml merge:true": () => Y.parse(src, { merge: true }),
  "yaml version 1.1": () => Y.parse(src, { version: "1.1" }),
  "yaml merge, no alias cap": () => Y.parse(src, { merge: true, maxAliasCount: -1 }),
};
const out = {};
for (const [name, fn] of Object.entries(readers)) {
  try {
    const v = fn();
    const snapshot = JSON.parse(JSON.stringify(v === undefined ? null : v));
    let shared = null;
    if (v && v.p && v.q && v.p.db && v.q.db && typeof v.p.db === "object") {
      v.p.db.host = "X";
      shared = v.q.db.host === "X";
    }
    out[name] = { ok: true, value: snapshot, shared };
  } catch (e) {
    out[name] = { ok: false, error: e.name || "Error" };
  }
}
process.stdout.write(JSON.stringify(out));
