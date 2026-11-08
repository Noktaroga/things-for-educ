const fs = require("fs");
const path = require("path");
const www = path.resolve(process.argv[2]);
const { loadPyodide } = require(path.join(www, "pyodide", "pyodide.js"));
(async () => {
  const py = await loadPyodide({ indexURL: path.join(www, "pyodide") + path.sep });
  await py.loadPackage(JSON.parse(fs.readFileSync(path.join(www, "pkgs.json"))));
  py.unpackArchive(new Uint8Array(fs.readFileSync(path.join(www, "app.zip"))), "zip", { extractDir: "/home/pyodide/app" });
  py.runPython("import sys\nsys.path.insert(0, '/home/pyodide/app')\nfrom pqclab import webapi");
  const d = py.globals.get("webapi").dispatch_json;
  const presets = JSON.parse(d("/api/presets", "{}"));
  for (const [name, cfg] of Object.entries(presets)) {
    const r = JSON.parse(d("/api/simulate", JSON.stringify({ config: cfg })));
    if (!r.handshake_ok) { console.error("FALLA", name, JSON.stringify(r).slice(0, 500)); process.exit(1); }
    console.log("OK", name, r.bytes.total, "bytes");
  }
  const a = JSON.parse(d("/api/attack_all", JSON.stringify({ config: presets.tls13_classic })));
  const h = a.attacks.find((x) => x.attack === "hndl");
  if (!h || !h.success) { console.error("FALLA hndl"); process.exit(1); }
  const ch = JSON.parse(d("/api/change", JSON.stringify({ config: Object.assign({}, presets.tls13_hybrid, { version: "1.2" }), field: "version" })));
  if (ch.config.kex !== "x25519" || !ch.cambios.length) { console.error("FALLA change", JSON.stringify(ch).slice(0, 400)); process.exit(1); }
  const k = JSON.parse(d("/api/knowledge", "{}"));
  if (!k.stages || !k.options.kex) { console.error("FALLA knowledge"); process.exit(1); }
  console.log("OK reglas y conocimiento");
  const c = JSON.parse(d("/api/compare", "{}"));
  console.log("OK compare", c.length, "top", c[0].total);
})().catch((e) => { console.error(e); process.exit(1); });
