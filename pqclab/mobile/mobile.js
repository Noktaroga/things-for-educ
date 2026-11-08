(function () {
  var status = function (t) { var e = document.getElementById("loading-msg"); if (e) e.textContent = t; };
  var ready = (async function () {
    status("CARGANDO PYTHON (WEBASSEMBLY)...");
    var py = await loadPyodide({ indexURL: new URL("pyodide/", location.href).href });
    var pkgs = await (await fetch("pkgs.json")).json();
    status("CARGANDO CRIPTOGRAFIA...");
    await py.loadPackage(pkgs);
    status("CARGANDO LABORATORIO...");
    var buf = await (await fetch("app.zip")).arrayBuffer();
    py.unpackArchive(buf, "zip", { extractDir: "/home/pyodide/app" });
    py.runPython("import sys\nsys.path.insert(0, '/home/pyodide/app')\nfrom pqclab import webapi");
    var d = document.getElementById("loading"); if (d) d.hidden = true;
    return py.globals.get("webapi").dispatch_json;
  })();
  ready.catch(function (e) { status("ERROR: " + e); });
  window.PQCLAB_BACKEND = function (path, body) {
    return ready.then(function (dispatch) {
      return new Promise(function (res) {
        setTimeout(function () { res(JSON.parse(dispatch(path, JSON.stringify(body || {})))); }, 40);
      });
    });
  };
})();
