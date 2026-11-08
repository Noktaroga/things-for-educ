/* @ds-bundle: {"format":4,"namespace":"NeoCorp","components":[{"name":"Window"},{"name":"Backdrop"},{"name":"Button"},{"name":"Steps"},{"name":"Analogy"},{"name":"Ticker"},{"name":"Icon"},{"name":"FlowDiagram"},{"name":"SequenceDiagram"},{"name":"StackDiagram"},{"name":"CodeWalk"},{"name":"Explainer"}]} */
(function () {
  var reduce = function () { return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches; };
  var cssMs = function (name, fallback) {
    var v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    var n = parseFloat(v);
    if (isNaN(n)) return fallback;
    return /ms$/.test(v) ? n : n * 1000;
  };
  var esc = function (s) { return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); };

  function typewriter(el, opts) {
    opts = opts || {};
    var text = opts.text != null ? opts.text : el.textContent;
    el.classList.add("nc-cursor");
    if (reduce()) { el.textContent = text; return Promise.resolve(); }
    var speed = opts.speed || cssMs("--dur-type", 28);
    el.textContent = "";
    return new Promise(function (done) {
      var i = 0;
      (function tick() {
        el.textContent = text.slice(0, ++i);
        if (i < text.length) setTimeout(tick, speed); else done();
      })();
    });
  }
  function wipe(el) { el.classList.remove("nc-enter"); void el.offsetWidth; el.classList.add("nc-enter"); }
  function stepper(list, opts) {
    opts = opts || {};
    var items = Array.prototype.slice.call(list.querySelectorAll(".nc-step"));
    var idx = opts.start || 0;
    function render() { items.forEach(function (it, i) { it.classList.toggle("is-active", i === idx); it.classList.toggle("is-done", i < idx); }); }
    render();
    var api = {
      next: function () { idx = Math.min(idx + 1, items.length - 1); render(); return idx; },
      prev: function () { idx = Math.max(idx - 1, 0); render(); return idx; },
      go: function (i) { idx = Math.max(0, Math.min(i, items.length - 1)); render(); return idx; },
      get index() { return idx; }
    };
    if (opts.auto && !reduce()) setInterval(function () { idx = (idx + 1) % items.length; render(); }, opts.auto);
    return api;
  }
  function ticker(el) {
    var track = el.querySelector(".nc-ticker-track");
    if (track && !track.dataset.doubled) { track.innerHTML += track.innerHTML; track.dataset.doubled = "1"; }
  }

  var ICONS = {
    user: ["Usuario", "M8 7a4 4 0 1 0 8 0a4 4 0 1 0-8 0M4 21v-2a5 5 0 0 1 5-5h6a5 5 0 0 1 5 5v2"],
    client: ["Cliente / navegador", "M3 4h18v16H3zM3 8h18M6 6h1M9 6h1"],
    server: ["Servidor", "M4 3h16v7H4zM4 14h16v7H4zM7 6.5h2M7 17.5h2"],
    function: ["Función serverless", "M3 3h18v18H3zM13 7h-1.5A1.5 1.5 0 0 0 10 8.5V17M8 11h5M14 13l3 4M17 13l-3 4"],
    container: ["Contenedor", "M3 7l9-4 9 4v10l-9 4-9-4zM3 7l9 4 9-4M12 11v10"],
    pod: ["Pod", "M3 3h18v18H3zM7 7h4v4H7zM13 13h4v4h-4z"],
    cluster: ["Cluster / orquestador", "M2 3h8v7H2zM14 3h8v7h-8zM8 14h8v7H8zM6 10v4h2M18 10v4h-2"],
    cloud: ["Nube / región", "M7 18a4 4 0 0 1-.5-8A6 6 0 0 1 18 9a4.5 4.5 0 0 1-.5 9z"],
    network: ["Red", "M12 3v6M12 15v6M3 12h6M15 12h6M9 9h6v6H9z"],
    gateway: ["Gateway / entrada", "M3 21V9l9-6 9 6v12M8 21v-7h8v7M2 21h20"],
    bff: ["BFF", "M2 3h7v5H2zM2 16h7v5H2zM15 9h7v6h-7zM9 5.5h3v13H9M12 12h3"],
    service: ["Microservicio", "M12 2l8.66 5v10L12 22l-8.66-5V7zM12 8l3.46 2v4L12 16l-3.46-2v-4z"],
    api: ["API / endpoint", "M8 6l-6 6 6 6M16 6l6 6-6 6M14 4l-4 16"],
    queue: ["Cola", "M2 7h20v10H2zM7 7v10M12 7v10M17 7v10"],
    event: ["Evento", "M13 2 4 14h7l-1 8 9-12h-7z"],
    message: ["Mensaje", "M3 5h18v14H3zM3 5l9 8 9-8"],
    database: ["Base de datos", "M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3v12c0 1.7-3.6 3-8 3s-8-1.3-8-3zM4 6c0 1.7 3.6 3 8 3s8-1.3 8-3M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"],
    cache: ["Cache", "M3 3h18v18H3zM13 6l-5 7h4l-1 5 5-7h-4z"],
    code: ["Código / terminal", "M3 3h18v18H3zM7 9l3 3-3 3M12 15h5"],
    types: ["Tipos", "M8 4H6v6l-2 2 2 2v6h2M16 4h2v6l2 2-2 2v6h-2M9 8h6M12 8v8"],
    variable: ["Variable / estado", "M3 6h18v12H3zM7 10l4 4M11 10l-4 4M14 11h4M14 13h4"],
    loop: ["Bucle / reintento", "M20 12a8 8 0 1 1-2.3-5.7M20 4v5h-5"],
    agent: ["Agente", "M5 8h14v12H5zM12 4v4M8.5 12h2v2h-2zM13.5 12h2v2h-2zM9 17h6M2 12v4M22 12v4"],
    model: ["Modelo / LLM", "M2 3h4v4H2zM2 10h4v4H2zM2 17h4v4H2zM18 10h4v4h-4zM6 5l12 7M6 12h12M6 19l12-7"],
    prompt: ["Prompt", "M3 4h18v12H9l-5 4v-4H3zM7 10h6M16 8v4"],
    tool: ["Herramienta", "M14 3a5 5 0 0 0-4.6 6.9L3 16.3V21h4.7l6.4-6.4A5 5 0 0 0 21 10l-3 3-3-1-1-3 3-3a5 5 0 0 0-3-3z"],
    memory: ["Memoria / contexto", "M12 3l9 5-9 5-9-5zM3 13l9 5 9-5M3 17l9 5 9-5"],
    vector: ["Embedding / vector", "M4 20V4M4 20h16M4 20l12-12M16 8h-5M16 8v5"],
    search: ["Búsqueda / retrieval", "M4 10a6 6 0 1 0 12 0a6 6 0 1 0-12 0M15 15l6 6"],
    key: ["Clave", "M3 12a4 4 0 1 0 8 0a4 4 0 1 0-8 0M11 12h10M17 12v4M21 12v3"],
    lock: ["Cifrado", "M5 11h14v10H5zM8 11V7a4 4 0 0 1 8 0v4M12 15v2"],
    hash: ["Hash", "M9 3 7 21M17 3l-2 18M4 8h17M3 16h17"],
    signature: ["Firma", "M3 21l4-1 12-12-3-3L4 17zM14 6l3 3M12 21h9"],
    certificate: ["Certificado", "M4 3h16v12H4zM8 7h8M8 11h5M14 15v6l2-1.5 2 1.5v-6"],
    handshake: ["Protocolo / intercambio", "M3 8h15l-3-3M21 16H6l3 3"],
    shield: ["Seguridad / escaneo", "M12 2l8 3v7c0 5-3.5 8.5-8 10-4.5-1.5-8-5-8-10V5zM8 12l3 3 5-6"],
    bug: ["Vulnerabilidad", "M8 8h8v11H8zM9 5l2 3M15 5l-2 3M4 11h4M16 11h4M4 16h4M16 16h4M12 8v11"],
    score: ["Scoring", "M3 17a9 9 0 0 1 18 0M12 17l5-6M3 21h18"],
    inventory: ["Inventario", "M3 4h4v4H3zM3 10h4v4H3zM3 16h4v4H3zM10 6h11M10 12h11M10 18h11"],
    chart: ["Gráfico", "M3 3v18h18M7 17v-4M11 17V8M15 17v-6M19 17V5"],
    table: ["Tabla / DataFrame", "M3 4h18v16H3zM3 9h18M3 14h18M9 4v16"],
    pipeline: ["Pipeline / transformación", "M2 9h6v6H2zM16 9h6v6h-6zM8 12h8M13 9l3 3-3 3"],
    framework: ["Framework / marco", "M3 3h8v8H3zM13 3h8v8h-8zM3 13h8v8H3zM13 13h8v8h-8z"],
    log: ["Log", "M5 3h10l4 4v14H5zM15 3v4h4M8 11h8M8 15h8M8 19h5"],
    clock: ["Latencia / tiempo", "M3 12a9 9 0 1 0 18 0a9 9 0 1 0-18 0M12 7v5l3 3"],
    error: ["Error", "M12 3l10 18H2zM12 10v5M12 18v.01"],
    ok: ["Correcto", "M4 12l5 5L20 6"]
  };
  function iconPath(name) { return (ICONS[name] || ICONS.code)[1]; }
  function icon(name, size) {
    size = size || 24;
    return '<svg class="nc-ic" width="' + size + '" height="' + size + '" viewBox="0 0 24 24" aria-hidden="true"><path d="' + iconPath(name) + '"/></svg>';
  }
  function iconGrid(el) {
    el.innerHTML = Object.keys(ICONS).map(function (k) {
      return '<div class="nc-icon-cell"><span class="nc-icon-box">' + icon(k, 28) + '</span><span class="nc-label">' + k + '</span><span class="nc-icon-desc">' + esc(ICONS[k][0]) + '</span></div>';
    }).join("");
  }

  var KINDS = { req: "Petición", res: "Respuesta", async: "Asíncrono", err: "Error" };
  function frame(el, spec, type) {
    var kinds = spec.kinds || ["req", "res"];
    var gl = spec.glossary ? Object.keys(spec.glossary).map(function (k) { return '<span class="nc-chip"><b>' + esc(k) + '</b> ' + esc(spec.glossary[k]) + '</span>'; }).join("") : "";
    el.classList.add("nc-dg");
    el.setAttribute("tabindex", "0");
    el.innerHTML =
      '<div class="nc-dg-head"><span class="nc-label nc-dg-type">DIAGRAMA // ' + type + '</span><h2 class="nc-dg-title">' + esc(spec.title) + '</h2>' + (spec.subtitle ? '<p class="nc-dg-sub">' + esc(spec.subtitle) + '</p>' : "") + '</div>' +
      '<div class="nc-dg-legend"><span class="nc-label">Leyenda</span>' + kinds.map(function (k) { return '<span class="nc-lg nc-lg-' + k + '"><i></i>' + KINDS[k] + '</span>'; }).join("") + '<span class="nc-lg nc-lg-active"><i></i>Paso actual</span></div>' +
      (gl ? '<div class="nc-dg-gloss"><span class="nc-label">Siglas</span>' + gl + '</div>' : "") +
      '<div class="nc-dg-canvas"></div>' +
      '<div class="nc-dg-cap"><div class="nc-cap-n"><span class="nc-label">Paso</span><b class="nc-cap-count">00/00</b></div><div><span class="nc-label">Qué pasa</span><p class="nc-cap-what"></p></div><div><span class="nc-label">Por qué</span><p class="nc-cap-why"></p></div><div class="nc-cap-codecell"><span class="nc-label">En código</span><pre class="nc-cap-code"></pre></div></div>' +
      '<div class="nc-dg-ctl"><button class="nc-btn" data-a="first" aria-label="Inicio">|&#9664;</button><button class="nc-btn" data-a="prev" aria-label="Anterior">&#9664;</button><button class="nc-btn nc-btn-primary" data-a="play">Reproducir</button><button class="nc-btn" data-a="next" aria-label="Siguiente">&#9654;</button><div class="nc-dg-bar"><i></i></div></div>';
    return { canvas: el.querySelector(".nc-dg-canvas"), el: el };
  }
  function controller(f, steps, show) {
    var el = f.el, i = 0, timer = null, playBtn = el.querySelector('[data-a="play"]');
    var per = steps.map(function (s) { return s.ms || 4200; });
    function render() {
      var s = steps[i];
      el.querySelector(".nc-cap-count").textContent = String(i + 1).padStart(2, "0") + "/" + String(steps.length).padStart(2, "0");
      var w = el.querySelector(".nc-cap-what"); w.textContent = s.what || "";
      el.querySelector(".nc-cap-why").textContent = s.why || "";
      var cc = el.querySelector(".nc-cap-codecell");
      cc.hidden = !s.code;
      el.querySelector(".nc-cap-code").textContent = s.code || "";
      el.querySelector(".nc-dg-bar i").style.width = ((i + 1) / steps.length * 100) + "%";
      var cap = el.querySelector(".nc-dg-cap"); cap.classList.remove("nc-enter"); void cap.offsetWidth; cap.classList.add("nc-enter");
      show(i, s);
    }
    function go(n) { i = Math.max(0, Math.min(n, steps.length - 1)); render(); }
    function stop() { if (timer) { clearTimeout(timer); timer = null; } playBtn.textContent = "Reproducir"; }
    function loop() { timer = setTimeout(function () { if (i >= steps.length - 1) { stop(); return; } go(i + 1); loop(); }, per[i]); }
    function play() { if (timer) { stop(); return; } if (i >= steps.length - 1) go(0); playBtn.textContent = "Pausa"; loop(); }
    el.addEventListener("click", function (e) {
      var a = e.target.closest("[data-a]"); if (!a) return;
      var k = a.dataset.a;
      if (k === "play") play(); else { stop(); if (k === "next") go(i + 1); if (k === "prev") go(i - 1); if (k === "first") go(0); }
    });
    el.addEventListener("keydown", function (e) {
      if (e.key === "ArrowRight") { e.preventDefault(); e.stopPropagation(); stop(); go(i + 1); }
      if (e.key === "ArrowLeft") { e.preventDefault(); e.stopPropagation(); stop(); go(i - 1); }
      if (e.key === " ") { e.preventDefault(); e.stopPropagation(); play(); }
    });
    go(0);
    return { go: go, play: play, stop: stop, get index() { return i; } };
  }
  function packet(svg, path, cls) {
    var old = svg.querySelector(".nc-pk"); if (old) old.remove();
    if (!path) return;
    var len = path.getTotalLength();
    var pk = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    pk.setAttribute("class", "nc-pk " + (cls || ""));
    pk.setAttribute("width", 12); pk.setAttribute("height", 12);
    svg.appendChild(pk);
    var place = function (t) { var p = path.getPointAtLength(len * t); pk.setAttribute("x", p.x - 6); pk.setAttribute("y", p.y - 6); };
    if (reduce()) { place(1); return; }
    var frames = 14, f = 0;
    place(0);
    var iv = setInterval(function () { f++; place(f / frames); if (f >= frames) clearInterval(iv); }, 70);
  }
  function svgEl(w, h) { return '<svg class="nc-svg" style="width:100%;min-width:' + w + 'px;max-width:' + Math.round(w * 1.25) + 'px;height:auto;margin:0 auto" width="' + w + '" height="' + h + '" viewBox="0 0 ' + w + ' ' + h + '">' +
    '<defs>' + ["req", "res", "async", "err", "on"].map(function (k) { return '<marker id="nc-ah-' + k + '" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path class="nc-ah nc-ah-' + k + '" d="M0 0L10 5L0 10z"/></marker>'; }).join("") + '</defs>'; }

  function flow(el, spec) {
    var f = frame(el, spec, "FLUJO");
    var ZW = spec.zoneWidth || 270, NW = 160, NH = 64, RH = spec.rowHeight || 140, TOP = 64, GX = (ZW - NW) / 2;
    var zones = spec.zones, byId = {};
    var maxRow = 0;
    spec.nodes.forEach(function (n) { n.zi = zones.indexOf(n.zone); n.x = n.zi * ZW + GX; n.y = TOP + (n.row || 0) * RH; byId[n.id] = n; maxRow = Math.max(maxRow, n.row || 0); });
    var W = zones.length * ZW, H = TOP + maxRow * RH + NH + 48;
    var s = svgEl(W, H);
    zones.forEach(function (z, i) { s += '<rect class="nc-zone' + (i % 2 ? " nc-zone-alt" : "") + '" x="' + (i * ZW) + '" y="0" width="' + ZW + '" height="' + H + '"/><text class="nc-zone-t" x="' + (i * ZW + 12) + '" y="24">' + esc(String(i + 1).padStart(2, "0") + " " + z.toUpperCase()) + '</text>'; });
    var pairs = {};
    spec.edges.forEach(function (e) { pairs[e.from + ">" + e.to] = 1; });
    spec.edges.forEach(function (e, k) {
      var a = byId[e.from], b = byId[e.to], d, kind = e.kind || "req";
      var both = !!pairs[e.to + ">" + e.from];
      var first = a.zi < b.zi || (a.zi === b.zi && a.y < b.y);
      var off = both ? (first ? -10 : 10) : 0, sh = both ? (first ? -1 : 1) : 0;
      var below = e.labelBelow != null ? e.labelBelow : (both && !first);
      if (a.zi === b.zi) {
        var x = a.x + NW / 2 + off;
        var y1 = a.y < b.y ? a.y + NH : a.y, y2 = a.y < b.y ? b.y : b.y + NH;
        d = "M" + x + " " + y1 + "V" + y2;
        e.bx = x; e.by = (y1 + y2) / 2 + sh * 14; e.lm = "side";
      } else if (a.y === b.y) {
        var r = b.zi > a.zi, sx = r ? a.x + NW : a.x, ex = r ? b.x : b.x + NW, y = a.y + NH / 2 + off;
        d = "M" + sx + " " + y + "H" + ex;
        e.bx = (sx + ex) / 2 + sh * 16; e.by = y; e.lm = below ? "below" : "above";
      } else {
        var L = a.zi < b.zi ? a : b, R = L === a ? b : a, vx = L.x + NW / 2 + (first ? -10 : 10) * (both ? 1 : 0);
        var hy = R.y + NH / 2 + off, vy = L.y < R.y ? L.y + NH : L.y;
        d = L === a ? "M" + vx + " " + vy + "V" + hy + "H" + R.x : "M" + R.x + " " + hy + "H" + vx + "V" + vy;
        e.bx = vx + (R.x - vx) * (both ? (first ? 0.4 : 0.6) : 0.5); e.by = hy; e.lm = below ? "below" : "above";
      }
      e.d = d;
      s += '<path class="nc-edge nc-edge-' + kind + '" data-e="' + k + '" d="' + d + '" marker-end="url(#nc-ah-' + kind + ')"/>';
    });
    spec.nodes.forEach(function (n) {
      s += '<g class="nc-node" data-n="' + n.id + '" transform="translate(' + n.x + ',' + n.y + ')"><rect width="' + NW + '" height="' + NH + '"/>' +
        '<g transform="translate(10,20)"><path class="nc-node-ic" d="' + iconPath(n.icon) + '"/></g>' +
        '<text class="nc-node-t" x="44" y="28">' + esc(n.label) + '</text>' + (n.sub ? '<text class="nc-node-s" x="44" y="46">' + esc(n.sub) + '</text>' : "") + '</g>';
    });
    spec.edges.forEach(function (e, k) {
      var lx = e.lm === "side" ? 16 : 10, ly = e.lm === "side" ? 15 : (e.lm === "below" ? 34 : -6), an = e.lm === "side" ? "start" : "middle";
      s += '<g class="nc-badge" data-b="' + k + '" transform="translate(' + (e.bx - 10) + ',' + (e.by - 10) + ')"><rect width="20" height="20"/><text x="10" y="15">' + (k + 1) + '</text>' + (e.label ? '<text class="nc-badge-l" x="' + (e.lm === "side" ? 26 : lx) + '" y="' + ly + '" text-anchor="' + an + '">' + esc(e.label) + '</text>' : "") + '</g>';
    });
    s += '</svg>';
    f.canvas.innerHTML = s;
    var svg = f.canvas.querySelector("svg");
    return controller(f, spec.steps, function (i, st) {
      svg.querySelectorAll(".is-on,.is-done").forEach(function (x) { x.classList.remove("is-on", "is-done"); });
      spec.steps.slice(0, i).forEach(function (p) { if (p.edge != null) { svg.querySelector('[data-e="' + p.edge + '"]').classList.add("is-done"); } });
      (st.nodes || []).forEach(function (id) { var g = svg.querySelector('[data-n="' + id + '"]'); if (g) g.classList.add("is-on"); });
      if (st.edge != null) {
        var p = svg.querySelector('[data-e="' + st.edge + '"]');
        p.classList.add("is-on"); svg.querySelector('[data-b="' + st.edge + '"]').classList.add("is-on");
        packet(svg, p, "nc-pk-" + (spec.edges[st.edge].kind || "req"));
      } else packet(svg, null);
    });
  }

  function sequence(el, spec) {
    var f = frame(el, spec, "SECUENCIA");
    var CW = spec.colWidth || 340, TOP = 84, RH = 56, A = spec.actors, M = spec.messages;
    var W = A.length * CW, H = TOP + M.length * RH + 30, ix = {};
    A.forEach(function (a, i) { ix[a.id] = i * CW + CW / 2; });
    var s = svgEl(W, H);
    A.forEach(function (a, i) {
      var x = ix[a.id];
      s += '<line class="nc-life" x1="' + x + '" y1="64" x2="' + x + '" y2="' + H + '"/>';
      s += '<g class="nc-actor" data-n="' + a.id + '" transform="translate(' + (x - (CW - 40) / 2) + ',8)"><rect width="' + (CW - 40) + '" height="56"/><g transform="translate(10,16)"><path class="nc-node-ic" d="' + iconPath(a.icon) + '"/></g><text class="nc-node-t" x="44" y="26">' + esc(a.label) + '</text>' + (a.sub ? '<text class="nc-node-s" x="44" y="44">' + esc(a.sub) + '</text>' : "") + '</g>';
    });
    M.forEach(function (m, k) {
      var y = TOP + k * RH + 28, x1 = ix[m.from], x2 = ix[m.to], d;
      if (m.from === m.to) d = "M" + x1 + " " + (y - 10) + "H" + (x1 + 44) + "V" + (y + 10) + "H" + (x1 + 4);
      else d = "M" + (x1 + (x2 > x1 ? 4 : -4)) + " " + y + "H" + (x2 + (x2 > x1 ? -4 : 4));
      var lx = m.from === m.to ? x1 + 52 : (x1 + x2) / 2;
      s += '<g class="nc-msg" data-m="' + k + '"><path class="nc-edge nc-edge-' + (m.kind || "req") + '" d="' + d + '" marker-end="url(#nc-ah-' + (m.kind || "req") + ')"/>' +
        '<rect class="nc-seq-n" x="' + (x1 + (m.from === m.to ? -30 : (x2 > x1 ? 10 : -30))) + '" y="' + (y - 22) + '" width="20" height="18"/><text class="nc-seq-nt" x="' + (x1 + (m.from === m.to ? -20 : (x2 > x1 ? 20 : -20))) + '" y="' + (y - 8) + '">' + (k + 1) + '</text>' +
        '<text class="nc-msg-t" x="' + lx + '" y="' + (y - 9) + '" text-anchor="' + (m.from === m.to ? "start" : "middle") + '">' + esc(m.label) + '</text></g>';
    });
    s += '</svg>';
    f.canvas.innerHTML = s;
    var svg = f.canvas.querySelector("svg");
    var steps = M.map(function (m) { return { what: m.what, why: m.why, code: m.code, ms: m.ms }; });
    return controller(f, steps, function (i) {
      svg.querySelectorAll(".nc-msg").forEach(function (g, k) { g.classList.toggle("is-on", k === i); g.classList.toggle("is-done", k < i); g.classList.toggle("is-todo", k > i); });
      svg.querySelectorAll(".nc-actor").forEach(function (g) { g.classList.toggle("is-on", g.dataset.n === M[i].from || g.dataset.n === M[i].to); });
      var g = svg.querySelector('[data-m="' + i + '"] path');
      packet(svg, g, "nc-pk-" + (M[i].kind || "req"));
    });
  }

  function stack(el, spec) {
    var f = frame(el, spec, "CAPAS");
    var layers = spec.layers.slice().reverse();
    f.el.querySelector(".nc-dg-legend").hidden = true;
    f.canvas.innerHTML = '<div class="nc-stack">' + layers.map(function (l, k) {
      var idx = spec.layers.length - 1 - k;
      return '<div class="nc-layer" data-l="' + idx + '" style="--depth:' + idx + '"><span class="nc-layer-n">' + String(idx + 1).padStart(2, "0") + '</span><span class="nc-layer-ic">' + icon(l.icon, 24) + '</span><span class="nc-layer-t"><b>' + esc(l.label) + '</b><small>' + esc(l.sub || "") + '</small></span><span class="nc-label nc-layer-e">' + esc(l.example || "") + '</span></div>';
    }).join("") + '</div>';
    var steps = spec.steps || spec.layers.map(function (l, k) { return { layer: k, what: l.what, why: l.why, code: l.code }; });
    return controller(f, steps, function (i, st) {
      f.canvas.querySelectorAll(".nc-layer").forEach(function (d) {
        var n = +d.dataset.l;
        d.classList.toggle("is-on", (st.layers || [st.layer]).indexOf(n) > -1);
      });
    });
  }

  function codewalk(el, spec) {
    var f = frame(el, spec, "CÓDIGO");
    f.el.querySelector(".nc-dg-legend").hidden = true;
    var lines = spec.code.replace(/\n$/, "").split("\n");
    f.canvas.innerHTML = '<div class="nc-cw"><div class="nc-cw-code"><div class="nc-cw-bar nc-label">' + esc(spec.file || "main") + ' // ' + esc(spec.lang || "") + '</div><ol>' +
      lines.map(function (l, k) { return '<li data-ln="' + (k + 1) + '"><span>' + (esc(l) || " ") + '</span></li>'; }).join("") +
      '</ol></div><div class="nc-cw-side"><div class="nc-cw-bar nc-label">Estado</div><table class="nc-cw-state"><tbody></tbody></table><div class="nc-cw-out"></div></div></div>';
    var prev = {};
    return controller(f, spec.steps, function (i, st) {
      var on = st.lines || [];
      f.canvas.querySelectorAll("li[data-ln]").forEach(function (li) {
        var n = +li.dataset.ln;
        li.classList.toggle("is-on", n >= on[0] && n <= (on[1] || on[0]));
      });
      var acc = {};
      spec.steps.slice(0, i + 1).forEach(function (p) { Object.keys(p.state || {}).forEach(function (k) { acc[k] = p.state[k]; }); });
      var ch = st.state || {};
      f.canvas.querySelector(".nc-cw-state tbody").innerHTML = Object.keys(acc).map(function (k) {
        return '<tr class="' + (k in ch ? "is-on" : "") + '"><th>' + esc(k) + '</th><td>' + esc(acc[k]) + '</td></tr>';
      }).join("") || '<tr><td class="nc-cw-empty">Sin variables todavía</td></tr>';
      var out = f.canvas.querySelector(".nc-cw-out"), t = null;
      spec.steps.slice(0, i + 1).forEach(function (p) { if (p.table) t = p; });
      if (t) {
        var tb = t.table, mk = {};
        (st.table && st.table.mark || []).forEach(function (m) { mk[m[0] + ":" + m[1]] = 1; });
        out.innerHTML = '<div class="nc-cw-bar nc-label">' + esc(tb.name || "DataFrame") + ' // ' + tb.rows.length + ' filas</div><div class="nc-tbl-wrap"><table class="nc-tbl"><thead><tr>' + tb.cols.map(function (c, ci) { return '<th class="' + ((st.table && (st.table.markCols || []).indexOf(ci) > -1) ? "is-on" : "") + '">' + esc(c) + '</th>'; }).join("") + '</tr></thead><tbody>' +
          tb.rows.map(function (r, ri) { return '<tr>' + r.map(function (c, ci) { return '<td class="' + ((mk[ri + ":" + ci] || (st.table && (st.table.markCols || []).indexOf(ci) > -1)) ? "is-on" : "") + '">' + esc(c) + '</td>'; }).join("") + '</tr>'; }).join("") + '</tbody></table></div>';
      } else out.innerHTML = "";
    });
  }


  function explainer(root, data) {
    var G = data.glossary || {}, terms = Object.keys(G).sort(function (a, b) { return b.length - a.length; });
    var re = terms.length ? new RegExp("(^|[^\\wÁÉÍÓÚáéíóúñÑ])(" + terms.map(function (t) { return t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }).join("|") + ")(?![\\wÁÉÍÓÚáéíóúñÑ])", "g") : null;
    var rich = function (t) {
      var h = esc(t || "");
      h = h.replace(/==(.+?)==/g, '<span class="nc-mark">$1</span>').replace(/`(.+?)`/g, '<code class="nc-x-code">$1</code>').replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
      if (re) h = h.replace(re, function (m, p, t2) { return p + '<abbr class="nc-x-term" title="' + esc(G[t2]) + '">' + t2 + '</abbr>'; });
      return h;
    };
    var S = data.screens, N = S.length, cur = 0, mounted = {};
    var pad = function (n) { return String(n).padStart(2, "0"); };
    var names = { idea: "Idea", analogy: "Analogía", flow: "Flujo", sequence: "Secuencia", stack: "Capas", code: "Código", steps: "Pasos", compare: "Comparación", text: "Piezas", mistake: "Error común", summary: "Resumen" };
    root.classList.add("nc-x");
    root.innerHTML =
      '<header class="nc-x-top"><span class="nc-led"></span><b class="nc-x-brand">NEO CORP 98</b><span class="nc-label nc-x-concept">' + esc(data.concept) + '</span><span class="nc-x-pos nc-label"></span><button class="nc-btn nc-x-railbtn" data-x="rail">Mapa</button><span class="nc-x-clock"></span></header>' +
      '<div class="nc-x-body"><aside class="nc-x-rail">' +
        '<section class="nc-win"><div class="nc-win-bar"><span class="nc-label">Contexto</span></div><div class="nc-win-body nc-x-ctx"><b class="nc-x-ctx-c">' + esc(data.concept) + '</b><p>' + rich(data.oneLiner) + '</p>' + (data.tags ? '<div class="nc-x-tags">' + data.tags.map(function (t) { return '<span class="nc-chip">' + esc(t) + '</span>'; }).join("") + '</div>' : "") + '</div></section>' +
        '<section class="nc-win"><div class="nc-win-bar"><span class="nc-label">Mapa</span></div><ol class="nc-x-map">' + S.map(function (sc, i) { return '<li><button data-go="' + i + '"><span class="nc-x-map-n">' + pad(i + 1) + '</span><span><small class="nc-label">' + esc(names[sc.type] || sc.type) + '</small>' + esc(sc.nav || sc.title || "") + '</span></button></li>'; }).join("") + '</ol></section>' +
        (terms.length ? '<section class="nc-win"><div class="nc-win-bar"><span class="nc-label">Siglas y términos</span></div><dl class="nc-x-gloss">' + Object.keys(G).map(function (k) { return '<dt>' + esc(k) + '</dt><dd>' + esc(G[k]) + '</dd>'; }).join("") + '</dl></section>' : "") +
      '</aside><main class="nc-x-main"><div class="nc-x-stage"><div class="nc-stage-horizon"></div></div><div class="nc-x-screens">' + S.map(function (sc, i) { return '<section class="nc-x-screen" data-s="' + i + '" hidden></section>'; }).join("") + '</div>' +
      '<nav class="nc-x-nav"><button class="nc-btn" data-x="prev">&#9664; Anterior</button><button class="nc-btn nc-btn-primary" data-x="next">Siguiente &#9654;</button><span class="nc-label nc-x-hint">Flechas para avanzar · enlace directo #s1, #s2...</span></nav></main></div>' +
      '<footer class="nc-ticker nc-x-ticker"><span class="nc-ticker-tag">SYS</span><div class="nc-ticker-track"></div></footer>';
    var $ = function (q) { return root.querySelector(q); };
    function head(sc, i) {
      return '<div class="nc-x-head nc-enter"><span class="nc-label nc-x-eye">' + pad(i + 1) + ' // ' + esc(sc.eyebrow || names[sc.type] || sc.type) + '</span><h1>' + esc(sc.title || "") + '</h1>' + (sc.lead ? '<p class="nc-x-lead">' + rich(sc.lead) + '</p>' : "") + '</div>';
    }
    function win(title, inner, cls) { return '<div class="nc-win nc-enter ' + (cls || "") + '"><div class="nc-win-bar"><span class="nc-led"></span><span class="nc-label">' + esc(title) + '</span><div class="nc-win-ctl"><span>_</span><span>x</span></div></div><div class="nc-win-body">' + inner + '</div></div>'; }
    function para(a) { return (Array.isArray(a) ? a : [a]).filter(Boolean).map(function (p) { return '<p>' + rich(p) + '</p>'; }).join(""); }
    var R = {
      idea: function (sc) { return (sc.body ? win(sc.window || "NUCLEO.TXT", para(sc.body), "d1") : "") + (sc.points ? '<div class="nc-x-grid nc-enter d2">' + sc.points.map(function (p) { return '<div class="nc-x-card">' + (p.icon ? '<span class="nc-icon-box">' + icon(p.icon, 24) + '</span>' : "") + '<b>' + esc(p.title) + '</b><p>' + rich(p.text) + '</p></div>'; }).join("") + '</div>' : ""); },
      analogy: function (sc) {
        return '<div class="nc-analogy nc-enter d1"><div><span class="nc-label">Concepto</span><strong>' + esc(sc.concept.name) + '</strong><span>' + rich(sc.concept.desc) + '</span></div><div class="nc-analogy-eq">&#8776;</div><div><span class="nc-label">Es como</span><strong>' + esc(sc.like.name) + '</strong><span>' + rich(sc.like.desc) + '</span></div></div>' +
          (sc.mapping ? win("EQUIVALENCIAS", '<table class="nc-tbl nc-x-map-t"><thead><tr><th>En la analogía</th><th></th><th>En la realidad</th></tr></thead><tbody>' + sc.mapping.map(function (m) { return '<tr><td>' + rich(m[0]) + '</td><td>&#8594;</td><td>' + rich(m[1]) + '</td></tr>'; }).join("") + '</tbody></table>', "d2") : "") +
          (sc.limit ? '<div class="nc-x-limit nc-enter d2"><span class="nc-label">Dónde falla la analogía</span><p>' + rich(sc.limit) + '</p></div>' : "");
      },
      steps: function (sc) { return '<ol class="nc-steps nc-enter d1">' + sc.items.map(function (it, k) { return '<li class="nc-step"><span class="nc-step-n">' + pad(k + 1) + '</span>' + (it.icon ? icon(it.icon, 24) : "") + '<span class="nc-label">' + esc(it.label) + '</span><span>' + rich(it.text) + '</span></li>'; }).join("") + '</ol>'; },
      compare: function (sc) { return win(sc.window || "COMPARACION.TBL", '<div class="nc-tbl-wrap"><table class="nc-tbl nc-x-cmp"><thead><tr>' + sc.cols.map(function (c) { return '<th>' + esc(c) + '</th>'; }).join("") + '</tr></thead><tbody>' + sc.rows.map(function (r) { return '<tr>' + r.map(function (c, k) { return k ? '<td>' + rich(c) + '</td>' : '<th>' + rich(c) + '</th>'; }).join("") + '</tr>'; }).join("") + '</tbody></table></div>', "d1"); },
      text: function (sc) { return '<div class="nc-x-grid nc-enter d1">' + sc.blocks.map(function (b) { return '<div class="nc-x-card">' + (b.icon ? '<span class="nc-icon-box">' + icon(b.icon, 24) + '</span>' : "") + '<b>' + esc(b.title) + '</b>' + para(b.text) + '</div>'; }).join("") + '</div>'; },
      mistake: function (sc) { return '<div class="nc-alert nc-enter d1"><span class="nc-label">Lo que se suele creer</span><p class="nc-x-wrong">' + rich(sc.wrong) + '</p></div>' + win("CORRECCION.TXT", '<span class="nc-label nc-x-ok">' + icon("ok", 20) + ' Lo correcto</span>' + para(sc.right) + (sc.why ? '<span class="nc-label">Por qué importa</span>' + para(sc.why) : ""), "d2"); },
      summary: function (sc) { return '<p class="nc-x-line nc-enter d1"><span class="nc-mark">' + esc(sc.line) + '</span></p><div class="nc-x-cols nc-enter d2">' + (sc.remember ? win("RECORDAR", '<ul class="nc-x-check">' + sc.remember.map(function (r) { return '<li>' + rich(r) + '</li>'; }).join("") + '</ul>') : "") + (sc.next ? win("SIGUIENTE", '<ul class="nc-x-check">' + sc.next.map(function (r) { return '<li>' + rich(r) + '</li>'; }).join("") + '</ul>') : "") + '</div>'; }
    };
    var D = { flow: flow, sequence: sequence, stack: stack, code: codewalk };
    function mount(i) {
      var sc = S[i], el = root.querySelector('[data-s="' + i + '"]');
      if (D[sc.type]) {
        if (!mounted[i]) { el.innerHTML = head(sc, i) + '<div class="nc-x-dg nc-enter d1"></div>'; var spec = sc.spec; spec.glossary = spec.glossary || pick(spec); D[sc.type](el.querySelector(".nc-x-dg"), spec); mounted[i] = 1; }
      } else el.innerHTML = head(sc, i) + (R[sc.type] ? R[sc.type](sc) : para(sc.body));
      el.querySelectorAll(".nc-enter").forEach(function (n) { wipe(n); });
      var lead = el.querySelector(".nc-x-lead");
      if (lead && !lead.querySelector("abbr,.nc-mark,code,b") && !reduce()) typewriter(lead);
      var st = el.querySelector(".nc-steps"); if (st && !st.dataset.on) { st.dataset.on = 1; stepper(st, { auto: 2200 }); }
    }
    function pick(spec) {
      var txt = JSON.stringify(spec), o = {};
      terms.forEach(function (t) { if (txt.indexOf(t) > -1) o[t] = G[t]; });
      return Object.keys(o).length ? o : null;
    }
    function tick(i) {
      var sc = S[i], items = [].concat(data.ticker || [], ["CONCEPTO: " + data.concept.toUpperCase(), "PANTALLA " + pad(i + 1) + " DE " + pad(N) + " // " + (sc.nav || sc.title || "").toUpperCase(), "SIGUIENTE: " + (S[i + 1] ? (S[i + 1].nav || S[i + 1].title).toUpperCase() : "FIN")], sc.ticker || []);
      var h = items.map(function (t) { return "<span>" + esc(t) + "</span>"; }).join("");
      $(".nc-ticker-track").innerHTML = h + h;
    }
    function go(i, keepHash) {
      i = Math.max(0, Math.min(i, N - 1)); cur = i;
      root.querySelectorAll(".nc-x-screen").forEach(function (s, k) { s.hidden = k !== i; });
      root.querySelectorAll(".nc-x-map button").forEach(function (b, k) { b.classList.toggle("is-on", k === i); b.classList.toggle("is-done", k < i); });
      $(".nc-x-pos").textContent = pad(i + 1) + "/" + pad(N);
      $('[data-x="prev"]').disabled = i === 0;
      $('[data-x="next"]').innerHTML = i === N - 1 ? "Volver al inicio &#9654;" : "Siguiente &#9654;";
      mount(i); tick(i);
      $(".nc-x-main").scrollTop = 0;
      if (!keepHash) { try { history.replaceState(null, "", "#s" + (i + 1)); } catch (e) {} }
    }
    root.addEventListener("click", function (e) {
      var g = e.target.closest("[data-go]"); if (g) { root.classList.remove("rail-open"); go(+g.dataset.go); return; }
      var x = e.target.closest("[data-x]"); if (!x) return;
      if (x.dataset.x === "rail") { root.classList.toggle("rail-open"); return; }
      if (x.dataset.x === "prev") go(cur - 1);
      if (x.dataset.x === "next") go(cur === N - 1 ? 0 : cur + 1);
    });
    document.addEventListener("keydown", function (e) {
      if (e.target.closest && e.target.closest(".nc-dg,input,textarea")) return;
      if (e.key === "ArrowRight" || e.key === "PageDown") { e.preventDefault(); go(cur + 1); }
      if (e.key === "ArrowLeft" || e.key === "PageUp") { e.preventDefault(); go(cur - 1); }
    });
    var clk = $(".nc-x-clock"), tc = function () { clk.textContent = new Date().toTimeString().slice(0, 8); };
    tc(); setInterval(tc, 1000);
    var m = /^#s(\d+)$/.exec(location.hash || "");
    go(m ? +m[1] - 1 : 0, true);
    return { go: go };
  }

  window.NeoCorp = { typewriter: typewriter, wipe: wipe, stepper: stepper, ticker: ticker, icon: icon, icons: ICONS, iconGrid: iconGrid, flow: flow, sequence: sequence, stack: stack, codewalk: codewalk, explainer: explainer };
})();
