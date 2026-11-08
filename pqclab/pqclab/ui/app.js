(function () {
  var NC = window.NeoCorp;
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
  var MOBILE = !!window.PQCLAB_BACKEND;
  var api = function (path, body) {
    if (MOBILE) return window.PQCLAB_BACKEND(path, body || null);
    return fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {}).then(function (r) { return r.json(); });
  };
  var CURRENT = "handshake", LAST_ATK = null;
  var KNOW = {};
  var CAT = null, PRESETS = {}, OWN = [], BARMAX = 1200;
  var SCREENS = [
    { id: "learn", label: "Lecciones", icon: "framework" },
    { id: "handshake", label: "Handshake", icon: "handshake" },
    { id: "attacks", label: "Ataques", icon: "bug" },
    { id: "compare", label: "Comparador", icon: "chart" },
    { id: "agents", label: "Agentes", icon: "agent" },
    { id: "decoys", label: "Señuelos", icon: "shield" },
    { id: "diary", label: "Bitácora", icon: "pipeline" }
  ].filter(function (s) { return !MOBILE || ["learn", "handshake", "attacks", "compare", "diary"].indexOf(s.id) >= 0; });
  var TICK = {
    learn: ["RUTA GUIADA // OBJETIVO, PASOS, HAZLO POR MI, VERIFICACION AUTOMATICA", "PREDICE ANTES DE VER: ASI SE FIJA LO APRENDIDO", "CADA CASILLA DEL MAPA SE ILUMINA AL VER UN CONCEPTO"],
    diary: ["BITACORA // TODO LO QUE VISTE Y CAMBIASTE, PARA REPASAR", "SE GUARDA EN ESTE NAVEGADOR"],
    handshake: ["HANDSHAKE // CLIENTE Y SERVIDOR ACUERDAN UN SECRETO", "PRE PQC = X25519 / ECDHE / RSA", "POST PQC = ML-KEM + X25519 HIBRIDO", "CADA BYTE MOSTRADO SE CALCULO DE VERDAD"],
    attacks: ["HNDL = CAPTURAR HOY, DESCIFRAR CUANDO EXISTA UN COMPUTADOR CUANTICO", "PFS = ROBAR LA CLAVE DEL SERVIDOR NO ABRE SESIONES PASADAS", "SYS OK // ATAQUES CON EVIDENCIA, NO CON ETIQUETAS"],
    compare: ["JUEZ DETERMINISTA // 60 SEGURIDAD 20 RENDIMIENTO 20 COMPATIBILIDAD", "MAS SEGURO NO SIEMPRE ES MAS USABLE"],
    agents: ["AUTOPROMPT -> HERRAMIENTAS -> RECOMPENSA -> PLAYBOOK", "ROLLBACK AUTOMATICO SI LA RECOMPENSA CAE", "NINGUN PARCHE SE APLICA SIN TU APROBACION"],
    decoys: ["SEÑUELO = PUERTA VIEJA QUE NADIE LEGITIMO USA", "JA3 / JA4 = HUELLA DEL CLIENTE TLS", "SOLO DEFENSA // SIN HACK-BACK"]
  };

  function ticker(id) {
    var t = $("#ticker-track"); t.dataset.doubled = "";
    t.innerHTML = TICK[id].map(function (x) { return "<span>" + esc(x) + "</span>"; }).join("");
    NC.ticker($("#ticker"));
  }

  function closePops() { while (POPS.length) POPS.pop().remove(); }

  function go(id) {
    if (id !== CURRENT) closePops();
    CURRENT = id;
    SCREENS.forEach(function (s, i) {
      var on = s.id === id;
      document.querySelector('[data-s="' + s.id + '"]').hidden = !on;
      $('#rail [data-go="' + s.id + '"]').classList.toggle("is-on", on);
      if (on) $("#pos").textContent = String(i + 1).padStart(2, "0") + "/" + String(SCREENS.length).padStart(2, "0");
    });
    ticker(id);
    location.hash = id;
    PQX.enter(id);
    if (id === "agents") loadAgents();
    if (id === "decoys") loadDecoys();
  }

  function rail() {
    $("#rail").innerHTML = SCREENS.map(function (s, i) {
      return '<button class="app-railbtn" data-go="' + s.id + '"><b>' + String(i + 1).padStart(2, "0") + "</b>" + NC.icon(s.icon, 20) + "<span>" + s.label + "</span></button>";
    }).join("");
    $("#rail").addEventListener("click", function (e) { var b = e.target.closest("[data-go]"); if (b) go(b.dataset.go); });
  }

  function win(title, body, cls) {
    return '<div class="nc-win nc-enter ' + (cls || "") + '"><div class="nc-win-bar"><span class="nc-led"></span><span class="nc-label">' + esc(title) + '</span><span class="nc-win-ctl"><span>_</span><span>x</span></span></div><div class="nc-win-body">' + body + "</div></div>";
  }

  var FIELDS_SEL = ["version", "kex", "sig", "ca_sig", "suite", "server_min_version", "client_min_version"];
  var FIELDS_CHK = ["mtls", "early_data", "anti_replay", "fallback_scsv", "verify_cert", "constant_time_rsa"];
  var STATUS_TXT = { ok: "SEGURO", debil: "DEBIL", roto: "ROTO", "-": "N/A", "depende del KEX": "DEPENDE" };
  var STATUS_CLS = { ok: "is-ok", debil: "", roto: "is-bad" };
  var RANK = { roto: 0, debil: 1, ok: 2 };

  function kk(v) { return typeof v === "boolean" ? String(v) : v; }
  function opt(field, v) { return ((KNOW.options || {})[field] || {})[kk(v)] || {}; }
  function fname(f) { return ((KNOW.fields || {})[f] || {}).nombre || f; }
  function stag(label, st) { return st && st !== "-" ? '<span class="app-tag ' + (STATUS_CLS[st] || "") + '">' + label + " " + (STATUS_TXT[st] || st) + "</span>" : ""; }

  var POPS = [];
  function popup(title, html, cls) {
    var box = $("#popups");
    var w = document.createElement("div");
    w.className = "nc-win nc-enter app-pop " + (cls || "");
    w.innerHTML = '<div class="nc-win-bar"><span class="nc-led"></span><span class="nc-label">' + esc(title) + '</span><span class="nc-win-ctl"><span data-close>x</span></span></div><div class="nc-win-body">' + html + "</div>";
    w.querySelector("[data-close]").addEventListener("click", function () { w.remove(); });
    box.prepend(w);
    POPS.unshift(w);
    while (POPS.length > 3) { var o = POPS.pop(); o.remove(); }
    var tw = w.querySelector("[data-type]");
    if (tw) NC.typewriter(tw); else PQX.glossify(w.querySelector(".nc-win-body"));
    if (!/pq-ask/.test(cls || "")) PQX.logPop(title, w);
    return w;
  }

  function fichaHtml(field, value) {
    PQX.seen("opt:" + field + ":" + kk(value));
    var o = opt(field, value), f = (KNOW.fields || {})[field] || {};
    var st = (KNOW.stages || []).filter(function (x) { return x.id === f.etapa; })[0];
    return (st ? '<span class="nc-label app-eye">ETAPA ' + String(st.n).padStart(2, "0") + " // " + esc(st.nombre).toUpperCase() + "</span>" : "") +
      '<p class="app-pop-what" data-type>' + esc(o.que_hace || f.que_es || "") + "</p>" +
      '<dl class="app-dl">' +
      (f.que_es ? "<dt>Campo</dt><dd>" + esc(f.que_es) + "</dd>" : "") +
      (o.aporta ? "<dt>Aporta a la cadena</dt><dd>" + esc(o.aporta) + "</dd>" : "") +
      (o.mundo_real ? "<dt>Mundo real</dt><dd>" + esc(o.mundo_real) + "</dd>" : "") +
      (o.riesgo ? "<dt>Riesgo</dt><dd>" + esc(o.riesgo) + "</dd>" : "") +
      "</dl>" + PQX.whereHtml(field, kk(value)) + ((o.clasico || o.cuantico) ? '<div class="app-badges">' + stag("CLASICO", o.clasico) + stag("CUANTICO", o.cuantico) + "</div>" : "");
  }

  function diffHtml(d) {
    var arrow = function (a, b, good) { var c = b === a ? "" : ((b > a) === good ? "is-ok" : "is-bad"); return '<span class="app-tag ' + c + '">' + a + " → " + b + "</span>"; };
    return '<div class="app-diffgrid">' +
      "<span>Puntaje total</span>" + arrow(d.total[0], d.total[1], true) +
      "<span>Seguridad</span>" + arrow(d.security[0], d.security[1], true) +
      "<span>Bytes handshake</span>" + arrow(d.bytes[0], d.bytes[1], false) +
      "<span>Viajes (RTT)</span>" + arrow(d.rtt[0], d.rtt[1], false) +
      "<span>Compatibilidad</span>" + arrow(d.compatibility[0], d.compatibility[1], true) + "</div>" +
      (d.nuevas_vulnerabilidades.length ? '<p class="app-pop-line"><b>Ahora vulnerable a:</b> ' + d.nuevas_vulnerabilidades.map(function (v) { return '<span class="app-tag is-bad">' + v + "</span>"; }).join(" ") + "</p>" : "") +
      (d.vulnerabilidades_eliminadas.length ? '<p class="app-pop-line"><b>Ya no vulnerable a:</b> ' + d.vulnerabilidades_eliminadas.map(function (v) { return '<span class="app-tag is-ok">' + v + "</span>"; }).join(" ") + "</p>" : "") +
      Object.keys(d.propiedades).map(function (k) { return '<p class="app-pop-line">' + esc(k) + ": " + d.propiedades[k][0] + " → " + d.propiedades[k][1] + "</p>"; }).join("") +
      (!d.nuevas_vulnerabilidades.length && !d.vulnerabilidades_eliminadas.length && d.total[0] === d.total[1] ? '<p class="app-muted">Sin cambio medible en seguridad.</p>' : "");
  }

  function chainHtml(c) {
    return (KNOW.stages || []).map(function (st) {
      var worst = { c: "ok", q: "ok" }, vals = [];
      st.campos.forEach(function (f) {
        if (c[f] === undefined) return;
        var o = opt(f, c[f]);
        if (FIELDS_SEL.indexOf(f) >= 0 && vals.indexOf(c[f]) < 0) vals.push(c[f]);
        if (o.clasico in RANK && RANK[o.clasico] < RANK[worst.c]) worst.c = o.clasico;
        if (o.cuantico in RANK && RANK[o.cuantico] < RANK[worst.q]) worst.q = o.cuantico;
      });
      if (st.id === "auth" && c.verify_cert === false) worst.c = "roto";
      if (st.id === "extras") { vals = [c.early_data ? "0-RTT" : "sin 0-RTT"]; if (c.early_data && !c.anti_replay) worst.c = "roto"; }
      if (st.id === "kdf") vals = [c.version === "1.3" ? "HKDF" : c.version === "1.2" ? "PRF SHA-256" : "PRF MD5+SHA1"];
      if (st.id === "kdf" && (c.version === "1.0" || c.version === "1.1")) worst.c = "debil";
      return '<button class="app-stage-box" data-stage="' + st.id + '"><b>' + String(st.n).padStart(2, "0") + "</b><span class=\"nc-label\">" + esc(st.nombre) + "</span><small>" + esc(vals.join(" · ")) + "</small><i class=\"app-st-c " + (STATUS_CLS[worst.c] || "") + "\">C</i><i class=\"app-st-q " + (STATUS_CLS[worst.q] || "") + "\">Q</i></button>";
    }).join('<span class="app-stage-arrow">→</span>');
  }

  function configForm(host, title, cfg, onRun, runLabel, autoRun) {
    cfg = Object.assign({}, PRESETS.tls13_classic, cfg || {});
    var field = function (f) { return '<div class="app-field"><label class="nc-label">' + esc(fname(f)) + ' <button class="app-q" data-help="' + f + '">?</button></label><select data-k="' + f + '"></select><small class="app-desc" data-desc="' + f + '"></small></div>'; };
    var html = '<div class="app-chain" data-chain></div><p class="app-muted app-hint">C = seguridad clasica hoy. Q = seguridad frente a un computador cuantico. Toca una etapa para entenderla.</p>' +
      '<div class="app-form"><div class="app-row"><label class="nc-label">Preset</label><select data-preset><option value="">--</option>' + Object.keys(PRESETS).map(function (p) { return "<option>" + p + "</option>"; }).join("") + '</select></div><div class="app-fields">' +
      FIELDS_SEL.map(field).join("") + '</div><div class="app-checks">' +
      FIELDS_CHK.map(function (k) { return '<div class="app-chk"><label><input type="checkbox" data-k="' + k + '">' + esc(fname(k)) + '</label> <button class="app-q" data-help="' + k + '">?</button><small class="app-desc" data-desc="' + k + '"></small></div>'; }).join("") +
      '</div><div class="app-row"><button class="nc-btn nc-btn-primary" data-run>' + (runLabel || "Ejecutar") + '</button><span class="app-muted" data-err></span></div></div>';
    host.innerHTML = win(title, html);
    var root = host.querySelector(".nc-win-body"), form = host.querySelector(".app-form"), state = { config: null };
    var read = function () {
      var c = {};
      form.querySelectorAll("select[data-k]").forEach(function (s) { c[s.dataset.k] = s.value; });
      form.querySelectorAll("input[data-k]").forEach(function (s) { c[s.dataset.k] = s.checked; });
      return c;
    };
    var apply = function (st) {
      var c = st.config; state.config = c;
      FIELDS_SEL.forEach(function (f) {
        var s = form.querySelector('select[data-k="' + f + '"]');
        s.innerHTML = st.options[f].map(function (o) {
          var label = o.value + (o.ok ? (o.motivos.length ? "  [ajusta otros campos]" : "") : "  [X] " + o.motivos[0]);
          return '<option value="' + esc(o.value) + '"' + (o.ok ? "" : " disabled") + (o.value === c[f] ? " selected" : "") + ' title="' + esc(o.motivos.join(" ")) + '">' + esc(label) + "</option>";
        }).join("");
        s.value = c[f];
      });
      FIELDS_CHK.forEach(function (f) {
        var i = form.querySelector('input[data-k="' + f + '"]');
        i.checked = !!c[f];
        var other = st.options[f].filter(function (o) { return o.value === !c[f]; })[0];
        i.disabled = other && !other.ok;
        i.title = other && !other.ok ? other.motivos.join(" ") : "";
      });
      FIELDS_SEL.concat(FIELDS_CHK).forEach(function (f) {
        var d = form.querySelector('[data-desc="' + f + '"]'), o = opt(f, c[f]);
        var irr = st.irrelevant[f];
        var lock = FIELDS_CHK.indexOf(f) >= 0 && form.querySelector('input[data-k="' + f + '"]').disabled ? " Bloqueado: " + form.querySelector('input[data-k="' + f + '"]').title : "";
        d.textContent = (irr ? irr : (o.aporta || "")) + lock;
        d.classList.toggle("is-irr", !!irr);
      });
      root.querySelector("[data-chain]").innerHTML = chainHtml(c);
    };
    var flash = function (f) {
      var et = ((KNOW.fields || {})[f] || {}).etapa;
      var b = root.querySelector('[data-stage="' + et + '"]');
      if (b) { b.classList.remove("is-flash"); void b.offsetWidth; b.classList.add("is-flash"); }
    };
    var err = form.querySelector("[data-err]");
    var run = function () { err.textContent = ""; return onRun(read(), function (m) { err.textContent = m || ""; }); };
    var change = function (f) {
      var old = state.config, cur = read();
      if (f === "sig" && old && old.ca_sig === old.sig) cur.ca_sig = cur.sig;
      return api("/api/change", { config: cur, field: f }).then(function (st) {
        if (st.error) { err.textContent = st.error; return; }
        apply(st); flash(f);
        var html = fichaHtml(f, st.config[f]);
        if (st.cambios.length) html += '<div class="app-adjust"><span class="nc-label">AJUSTES AUTOMATICOS</span>' + st.cambios.map(function (x) { return "<p><b>" + esc(fname(x.campo)) + ":</b> " + esc(x.antes) + " → " + esc(x.despues) + "<br><span class=\"app-muted\">" + esc(x.regla) + " " + esc(x.por_que) + "</span></p>"; }).join("") + "</div>";
        html += '<div data-diff><span class="nc-label">EFECTO EN LA CADENA</span><p class="app-muted">Midiendo antes y despues...</p></div>';
        PQX.on("change", { field: f, value: st.config[f], old: old });
        var diffP = api("/api/diff", { old: old, new: st.config });
        var show = function (verdict) {
          var w = popup(fname(f).toUpperCase() + " = " + String(st.config[f]).toUpperCase(), (verdict || "") + html);
          diffP.then(function (d) {
            var box = w.querySelector("[data-diff]");
            if (box) box.innerHTML = '<span class="nc-label">EFECTO EN LA CADENA</span>' + (d.error ? '<p class="app-muted">' + esc(d.error) + "</p>" : diffHtml(d));
            if (!d.error) PQX.on("diff", { field: f, d: d });
          });
        };
        if (PQX.predictOn() && old) PQX.ask(f, diffP, show); else show("");
        if (autoRun) run();
      });
    };
    form.addEventListener("change", function (e) {
      var k = e.target.dataset && e.target.dataset.k;
      if (k) change(k);
    });
    form.querySelector("[data-preset]").addEventListener("change", function (e) {
      if (!e.target.value) return;
      var name = e.target.value, old = state.config;
      api("/api/options", { config: PRESETS[name] }).then(function (st) {
        apply(st);
        popup("PRESET " + name.toUpperCase(), '<p class="app-pop-what" data-type>Configuracion de referencia cargada. Cada etapa de la cadena:</p>' +
          (KNOW.stages || []).map(function (sg) { return "<p class=\"app-pop-line\"><b>" + String(sg.n).padStart(2, "0") + " " + esc(sg.nombre) + ":</b> " + esc(sg.campos.filter(function (f) { return FIELDS_SEL.indexOf(f) >= 0; }).map(function (f) { return st.config[f]; }).filter(function (v, i, a) { return a.indexOf(v) === i; }).join(" · ") || "-") + "</p>"; }).join("") +
          '<div data-diff><span class="nc-label">EFECTO EN LA CADENA</span><p class="app-muted">Midiendo...</p></div>');
        var w = POPS[0];
        api("/api/diff", { old: old, new: st.config }).then(function (d) { var b = w.querySelector("[data-diff]"); if (b && !d.error) b.innerHTML = '<span class="nc-label">EFECTO EN LA CADENA</span>' + diffHtml(d); });
        e.target.value = "";
        if (autoRun) run();
      });
    });
    root.addEventListener("click", function (e) {
      var h = e.target.closest("[data-help]");
      if (h) { e.preventDefault(); var f = h.dataset.help; popup(fname(f).toUpperCase(), fichaHtml(f, read()[f])); return; }
      var sb = e.target.closest("[data-stage]");
      if (sb) {
        var sg = (KNOW.stages || []).filter(function (x) { return x.id === sb.dataset.stage; })[0], c = read();
        PQX.seen("stage:" + sg.id);
        popup("ETAPA " + String(sg.n).padStart(2, "0") + " // " + sg.nombre.toUpperCase(), '<p class="app-pop-what" data-type>' + esc(sg.que_pasa) + '</p><dl class="app-dl"><dt>Por que importa</dt><dd>' + esc(sg.por_que) + "</dd>" +
          sg.campos.filter(function (f) { return c[f] !== undefined; }).map(function (f) { var o = opt(f, c[f]); return "<dt>" + esc(fname(f)) + " = " + esc(String(c[f])) + "</dt><dd>" + esc(o.que_hace || "") + "</dd>"; }).join("") + "</dl>");
      }
    });
    var ready = api("/api/options", { config: cfg }).then(apply);
    return {
      read: read,
      write: function (c) { return api("/api/options", { config: c }).then(apply); },
      set: function (f, v) {
        var el = form.querySelector('[data-k="' + f + '"]'); if (!el) return;
        if (el.type === "checkbox") el.checked = !!v; else el.value = v;
        el.dispatchEvent(new Event("change", { bubbles: true }));
      },
      run: function () { return ready.then(run); },
      ready: ready
    };
  }

  var WHY = {
    "ClientHello": function (c, m) { return c.version === "1.3" ? "Abre la conversación y adelanta su mitad del secreto (key_share " + c.kex + ") para ahorrar un viaje de ida y vuelta." : "Abre la conversación: propone versión " + c.version + " y la suite. Aún no envía material de claves."; },
    "ServerHello": function (c) { return c.version === "1.3" ? "El servidor responde con su key_share. Desde este momento ambos pueden derivar las claves de handshake: todo lo siguiente va cifrado." : "Fija versión y suite. El random del servidor entra en la derivación de claves."; },
    "EncryptedExtensions": function () { return "Extensiones que en TLS 1.2 viajaban en claro. En 1.3 ya van cifradas: menos metadatos expuestos."; },
    "CertificateRequest": function () { return "mTLS: el servidor exige que el cliente también pruebe su identidad con un certificado."; },
    "Certificate": function (c) { return "Cadena hoja + intermedia firmada con " + c.ca_sig + ". El cliente la valida contra la raíz preinstalada. Con ML-DSA esta cadena crece varios KB."; },
    "ServerKeyExchange": function (c) { return "Parámetros " + c.kex + " del servidor, firmados con su clave del certificado (" + c.sig + ") para que nadie los cambie en el camino."; },
    "ServerHelloDone": function () { return "El servidor terminó su turno. TLS 1.2 necesita este viaje extra: 2 RTT en total."; },
    "Certificate(cliente)": function () { return "El cliente envía su propio certificado (mTLS)."; },
    "ClientKeyExchange": function (c) { return c.kex === "rsa" ? "El cliente cifra el secreto con la clave RSA del certificado. Quien robe esa clave en el futuro descifra TODO lo grabado: sin PFS." : "El cliente envía su mitad efímera " + c.kex + ". Ambos calculan el mismo secreto sin transmitirlo."; },
    "CertificateVerify(cliente)": function () { return "El cliente firma el transcript: prueba que posee la clave privada de su certificado."; },
    "CertificateVerify": function (c) { return "El servidor firma todo el transcript con " + c.sig + ". Prueba posesión de la clave privada. Si la firma es clásica, un computador cuántico podría falsificarla en el futuro."; },
    "ChangeCipherSpec": function () { return "Aviso heredado: desde aquí los mensajes van cifrados con las claves recién derivadas."; },
    "Finished(cifrado)": function () { return "MAC sobre todos los mensajes del handshake. Si alguien alteró algo en el camino, aquí falla."; },
    "Finished": function () { return "MAC sobre el transcript con la clave finished. Cierra el handshake y confirma que nadie lo alteró."; },
    "ApplicationData": function (c) { return "Primer dato real (una petición HTTP) cifrado con " + c.suite + ". Esto es lo que un atacante HNDL graba hoy."; },
    "EarlyData(0-RTT)": function (c) { return "Datos enviados antes de terminar el handshake. Rápidos, pero repetibles si no hay anti_replay (" + c.anti_replay + ")."; }
  };

  function seqSpec(r) {
    var c = r.config;
    return {
      title: "TLS " + c.version + " // " + c.kex + " + " + c.sig,
      subtitle: c.suite + (c.mtls ? " // mTLS" : "") + (c.early_data ? " // 0-RTT" : ""),
      kinds: ["req", "res"],
      colWidth: Math.max(170, Math.min(300, Math.floor((window.innerWidth - (window.innerWidth > 1100 ? 700 : 90)) / 2))),
      glossary: { KEX: "intercambio de claves", RTT: "viaje de ida y vuelta", PFS: "secreto perfecto hacia adelante" },
      actors: [{ id: "c", icon: "client", label: "Cliente", sub: "navegador" }, { id: "s", icon: "server", label: "Servidor", sub: "banco.lab" }],
      messages: r.messages.map(function (m) {
        var f = Object.keys(m.fields || {}).map(function (k) { return k + ": " + JSON.stringify(m.fields[k]); }).join("\n");
        return {
          from: m.dir === "C->S" ? "c" : "s", to: m.dir === "C->S" ? "s" : "c", kind: m.dir === "C->S" ? "req" : "res",
          label: (m.encrypted ? "{" + m.name.replace("(cifrado)", "") + "}" : m.name) + " · " + m.size + " B",
          what: m.name + (m.encrypted ? " viaja cifrado (las llaves {} lo indican). " : " viaja en claro. ") + m.size + " bytes en el cable.",
          why: (WHY[m.name] || WHY[m.name.replace("(cifrado)", "")] || function () { return ""; })(c, m),
          code: (f ? f + "\n" : "") + "hex: " + m.hex + (m.hex.length >= 96 ? "..." : ""),
          ms: 3600
        };
      })
    };
  }

  function metrics(r) {
    var p = r.properties, b = r.bytes;
    var tag = function (ok, label) { return '<span class="app-tag ' + (ok ? "is-ok" : "is-bad") + '">' + label + "</span>"; };
    BARMAX = Math.max(BARMAX, Math.max.apply(null, r.messages.map(function (m) { return m.size; })));
    var max = BARMAX;
    return '<div class="app-metrics">' +
      [["bytes total", b.total], ["RTT", r.rtt], ["ms cripto", r.ms_total], ["ClientHello", b.client_hello]].map(function (x) { return '<div class="app-metric"><small>' + x[0] + "</small><b>" + x[1] + "</b></div>"; }).join("") +
      '</div><div class="app-badges">' + tag(p.pfs, "PFS") + tag(p.pq_kex, "KEX POST-CUANTICO") + tag(p.pq_auth, "FIRMA POST-CUANTICA") + (p.hybrid_kex ? tag(true, "HIBRIDO") : "") + tag(r.handshake_ok, r.handshake_ok ? "HANDSHAKE OK" : "HANDSHAKE FALLA") + "</div>" +
      '<div class="app-bars">' + r.messages.map(function (m) { return '<div class="app-bar"><span>' + (m.dir === "C->S" ? "→ " : "← ") + esc(m.name) + '</span><span><i class="' + (m.encrypted ? "is-enc" : "") + '" style="width:' + Math.max(1, m.size / max * 100) + '%"></i></span><b>' + m.size + "</b></div>"; }).join("") + "</div>" +
      '<ul class="app-checklist">' + r.checks.map(function (c) { return '<li class="' + (c.ok ? "" : "is-bad") + '">' + esc(c.paso) + "</li>"; }).join("") + "</ul>" +
      '<details><summary class="nc-label nc-link">SSLKEYLOGFILE</summary><pre class="app-keylog">' + esc(r.keylog.join("\n")) + "</pre></details>";
  }

  var HS = {};
  function hsColumn(key, cfg) {
    var col = document.createElement("div"); col.className = "app-col";
    col.innerHTML = '<div data-f></div><div data-m></div><div data-d></div>';
    $("#hs-cols").appendChild(col);
    HS[key] = configForm(col.querySelector("[data-f]"), "CONFIG_" + key + ".INI", cfg, function (c, err) {
      col.querySelector("[data-m]").innerHTML = win("MIDIENDO...", '<p class="app-muted">Generando claves y firmando. ML-DSA en Python puro tarda unos segundos.</p>');
      return api("/api/simulate", { config: c }).then(function (r) {
        if (r.error) { col.querySelector("[data-m]").innerHTML = ""; err(r.error); return; }
        HS[key].last = r;
        PQX.on("hs", { key: key, config: r.config, result: r });
        col.querySelector("[data-m]").innerHTML = win("METRICAS_" + key, metrics(r));
        var d = col.querySelector("[data-d]"); d.innerHTML = '<div class="nc-win nc-enter"><div class="nc-win-body"></div></div>';
        NC.sequence(d.querySelector(".nc-win-body"), seqSpec(r));
      });
    }, "Ejecutar " + key, true);
  }

  function runPair(a, b) {
    return Promise.all([HS.A.write(a), HS.B.write(b)]).then(function () { return HS.A.run(); }).then(function () { return HS.B.run(); });
  }

  function initHandshake() {
    hsColumn("A", PRESETS.tls13_classic);
    hsColumn("B", PRESETS.tls13_hybrid);
    $("#btn-prepost").addEventListener("click", function () { runPair(PRESETS.tls13_classic, PRESETS.tls13_hybrid); });
    $("#btn-legacy").addEventListener("click", function () { runPair(PRESETS.legacy_tls10, PRESETS.tls13_hybrid_composite); });
    $("#btn-tocompare").addEventListener("click", function () { OWN.push(HS.A.read(), HS.B.read()); $("#cmp-own").textContent = OWN.length + " configs propias en cola"; go("compare"); runCompare(); });
  }

  var ATK = null;

  function initAttacks() {
    ATK = configForm($("#atk-form"), "OBJETIVO.CFG", PRESETS.legacy_tls10, function (c, err) {
      $("#atk-score").innerHTML = win("ATACANDO...", '<p class="app-muted">Ejecutando 12 ataques con evidencia real.</p>');
      return api("/api/attack_all", { config: c }).then(function (r) {
        if (r.error || r.score.error) { $("#atk-score").innerHTML = ""; err(r.error || r.score.error); return; }
        var s = r.score;
        LAST_ATK = { config: c, total: s.total, vulnerabilidades: s.vulnerabilities };
        $("#atk-score").innerHTML = win("PUNTAJE.SYS", '<div class="app-metrics">' + [["total", s.total], ["seguridad", s.security], ["rendimiento", s.performance], ["compatib.", s.compatibility]].map(function (x) { return '<div class="app-metric"><small>' + x[0] + "</small><b>" + x[1] + "</b></div>"; }).join("") + '</div><div class="app-badges">' + (s.vulnerabilities.length ? s.vulnerabilities.map(function (v) { return '<span class="app-tag is-bad">' + v + "</span>"; }).join("") : '<span class="app-tag is-ok">SIN VULNERABILIDADES CONOCIDAS</span>') + "</div>");
        var h = r.attacks.filter(function (a) { return a.attack === "hndl"; })[0];
        $("#atk-hndl").innerHTML = h && h.success ? '<div class="nc-alert nc-enter"><span class="nc-label">ERROR COMUN // "NADIE PUEDE LEER ESTO HOY"</span><p>El oráculo cuántico recuperó la petición grabada:</p><pre class="app-keylog">' + esc(h.evidence.texto_recuperado) + "</pre><p>Mitigación: " + esc(h.mitigation) + "</p></div>" : "";
        PQX.showAttacks(r.attacks, r.score.config);
        PQX.on("attack", { config: r.score.config, results: r.attacks, score: s });
      });
    }, "Atacar", true);
  }

  function mitigate(id) {
    var fix = ((KNOW.ataques || {})[id] || {}).mitigacion;
    if (!fix || !ATK) return Promise.resolve();
    go("attacks");
    var before = ATK.read(), chain = Promise.resolve(Object.assign({}, before));
    Object.keys(fix).forEach(function (f) {
      chain = chain.then(function (c) {
        c = Object.assign({}, c); c[f] = fix[f];
        return api("/api/change", { config: c, field: f }).then(function (st) { return st.error ? c : st.config; });
      });
    });
    return chain.then(function (after) {
      PQX.on("mitigate", { id: id });
      return ATK.write(after).then(function () {
        var w = popup("MITIGACION // " + id.toUpperCase(), '<p class="app-pop-what">' + esc(((KNOW.ataques || {})[id] || {}).mitigacion_txt || "") + '</p><p class="app-pop-line"><b>Cambios:</b> ' + Object.keys(fix).map(function (f) { return esc(fname(f)) + " → " + esc(String(after[f])); }).join(" · ") + '</p><div data-diff><span class="nc-label">EFECTO EN LA CADENA</span><p class="app-muted">Midiendo...</p></div>');
        api("/api/diff", { old: before, new: after }).then(function (d) { var b = w.querySelector("[data-diff]"); if (b && !d.error) b.innerHTML = '<span class="nc-label">EFECTO EN LA CADENA</span>' + diffHtml(d); });
        return ATK.run();
      });
    });
  }

  function mini(v) { return '<div class="app-mini"><i style="width:' + Math.max(1, v) + '%"></i><span>' + v + "</span></div>"; }
  function cfgShort(c) { return "TLS " + c.version + " · " + c.kex + " · " + c.sig + (c.ca_sig && c.ca_sig !== c.sig ? "/" + c.ca_sig : "") + " · " + c.suite + (c.mtls ? " · mTLS" : "") + (c.early_data ? " · 0RTT" : ""); }

  function runCompare() {
    $("#cmp-tbl").innerHTML = "<tr><td>Calculando...</td></tr>";
    api("/api/compare", { configs: OWN.length ? Object.values(PRESETS).concat(OWN) : null }).then(function (rows) {
      $("#cmp-tbl").innerHTML = "<tr><th>#</th><th>configuración</th><th>total</th><th>seguridad</th><th>rendimiento</th><th>compat.</th><th>bytes</th><th>vulnerabilidades</th></tr>" + rows.map(function (r, i) {
        if (r.error) return "<tr><td>" + (i + 1) + "</td><td>" + esc(JSON.stringify(r.config)) + '</td><td colspan="6">' + esc(r.error) + "</td></tr>";
        return "<tr" + (i === 0 ? ' class="is-on"' : "") + "><td>" + (i + 1) + "</td><td>" + esc(cfgShort(r.config)) + '</td><td class="app-cellbar">' + mini(r.total) + '</td><td class="app-cellbar">' + mini(r.security) + '</td><td class="app-cellbar">' + mini(r.performance) + '</td><td class="app-cellbar">' + mini(r.compatibility) + "</td><td>" + r.bytes.total + "</td><td>" + esc(r.vulnerabilities.join(", ") || "-") + "</td></tr>";
      }).join("");
    });
  }

  function spark(vals) {
    if (!vals.length) return '<svg class="app-spark" viewBox="0 0 200 48"></svg>';
    var mn = Math.min.apply(null, vals.concat([0])), mx = Math.max.apply(null, vals.concat([1])), n = vals.length;
    var pts = vals.map(function (v, i) { return [n === 1 ? 100 : 6 + i * 188 / (n - 1), 42 - (v - mn) / ((mx - mn) || 1) * 36]; });
    return '<svg class="app-spark" viewBox="0 0 200 48" preserveAspectRatio="none"><polyline points="' + pts.map(function (p) { return p.join(","); }).join(" ") + '"/>' + pts.map(function (p) { return '<circle cx="' + p[0] + '" cy="' + p[1] + '" r="2.5"/>'; }).join("") + "</svg>";
  }

  var AGICON = { investigador: "search", arquitecto: "framework", redteam: "bug", juez: "score", laboratorista: "pipeline", integrador: "code", tester: "ok", deception: "shield" };

  function loadAgents() {
    api("/api/engine").then(function (k) {
      $("#api-msg").textContent = k.ok ? "Motor: Claude CLI " + k.version + " con tu sesión. Sin API key." : "Claude CLI no disponible: " + (k.error || "") + ". Instala Claude Code y ejecuta claude una vez para iniciar sesión.";
    });
    api("/api/agents").then(function (a) {
      if (!$("#agent-btns").children.length) {
        $("#agent-btns").innerHTML = Object.keys(a).map(function (n) { return '<button class="nc-btn app-btn-s" data-agent="' + n + '">' + n + "</button>"; }).join("");
      }
      $("#agent-cards").innerHTML = Object.keys(a).map(function (n) {
        var x = a[n], r = x.rewards, pb = x.playbook;
        return '<div class="app-card"><h3>' + NC.icon(AGICON[n] || "agent", 20) + esc(n) + '</h3><p>' + esc(x.mission.slice(0, 180)) + '...</p>' + spark(r) + '<span class="nc-label app-muted">recompensa ' + (r.length ? r[r.length - 1] : "-") + " // playbook v" + pb.version + "</span>" + (pb.rules && pb.rules.length ? "<details><summary>" + pb.rules.length + " reglas aprendidas</summary><ol>" + pb.rules.map(function (q) { return "<li>" + esc(q) + "</li>"; }).join("") + "</ol></details>" : "") + "</div>";
      }).join("");
    });
    api("/api/report").then(function (r) {
      $("#findings").innerHTML = r.hallazgos.length ? r.hallazgos.map(function (f) { return '<div class="app-find"><b>' + esc(f.titulo) + "</b><p>" + esc(f.impacto) + "</p>" + (f.fuentes || []).slice(0, 3).map(function (u) { return '<a class="nc-link" target="_blank" rel="noopener" href="' + esc(u) + '">' + esc(u) + "</a>"; }).join("") + "</div>"; }).join("") : '<p class="app-muted">Sin hallazgos. Ejecuta el investigador.</p>';
      $("#best-tbl").innerHTML = r.mejores.length ? "<tr><th>total</th><th>seguridad</th><th>configuración</th><th>vulns</th></tr>" + r.mejores.map(function (b) { return "<tr><td>" + b.total + "</td><td>" + b.seguridad + "</td><td>" + esc(cfgShort(b.config)) + "</td><td>" + esc((b.vulns || []).join(", ") || "-") + "</td></tr>"; }).join("") : "<tr><td>Sin configuraciones aún.</td></tr>";
      $("#experiments").innerHTML = r.experimentos.length ? r.experimentos.map(function (e) { return '<div class="app-find"><b>' + esc(e.titulo) + "</b><p>" + esc(e.conclusion) + "</p></div>"; }).join("") : '<p class="app-muted">Sin experimentos aún.</p>';
      $("#patch-tbl").innerHTML = r.parches.length ? "<tr><th>id</th><th>ciclo</th><th>título</th><th>estado</th><th></th></tr>" + r.parches.map(function (p) {
        return "<tr><td>" + p.id + "</td><td>" + p.cycle + "</td><td>" + esc(p.title) + '</td><td><span class="app-tag ' + (p.status === "validated" || p.status === "applied" ? "is-ok" : p.status === "staged" ? "" : "is-bad") + '">' + esc(p.status) + '</span></td><td><button class="nc-btn app-btn-s" data-pv="' + p.id + '">ver</button> <button class="nc-btn app-btn-s" data-pval="' + p.id + '">validar</button> ' + (p.status === "validated" ? '<button class="nc-btn nc-btn-primary app-btn-s" data-pap="' + p.id + '">aprobar</button>' : "") + "</td></tr>";
      }).join("") : "<tr><td>Sin parches.</td></tr>";
    });
  }

  function showDiff(d) {
    var el = $("#patch-diff"); el.hidden = false;
    el.innerHTML = String(d || "").split("\n").map(function (l) { return '<span class="' + (l[0] === "+" ? "add" : l[0] === "-" ? "del" : "") + '">' + esc(l) + "</span>"; }).join("\n");
  }

  var polling = null;
  function poll() {
    api("/api/job").then(function (j) {
      var s = $("#job-state");
      s.textContent = j.running ? "EN CURSO // " + (j.kind || "").toUpperCase() : j.error ? "ERROR" : j.kind ? "TERMINADO" : "INACTIVO";
      s.classList.toggle("is-run", j.running);
      var lines = j.log.slice();
      if (j.error) lines.push("ERROR: " + j.error);
      if (lines.length) { $("#console").textContent = lines.join("\n"); $("#console").scrollTop = 1e9; }
      if (!j.running && polling) { clearInterval(polling); polling = null; loadAgents(); }
    });
  }
  function startJob(path, body) {
    api(path, body).then(function (r) {
      if (r.error) { $("#console").textContent = "ERROR: " + r.error; return; }
      $("#console").textContent = "SYS OK // TRABAJO INICIADO";
      if (!polling) polling = setInterval(poll, 1500);
      poll();
    });
  }

  function initAgents() {
    $("#goal").value = "Encontrar la configuracion TLS mas segura frente a adversarios clasicos y cuanticos sin degradar compatibilidad ni rendimiento para un banco, y mejorar continuamente el laboratorio.";
    $("#btn-run").addEventListener("click", function () { startJob("/api/run", { cycles: +$("#cycles").value || 1, goal: $("#goal").value }); });
    $("#agent-btns").addEventListener("click", function (e) { var b = e.target.closest("[data-agent]"); if (b) startJob("/api/agent", { name: b.dataset.agent, goal: $("#goal").value }); });
    $("#patch-tbl").addEventListener("click", function (e) {
      var b = e.target.closest("button"); if (!b) return;
      if (b.dataset.pv) api("/api/patch?id=" + b.dataset.pv).then(function (p) { showDiff(p.diff); });
      if (b.dataset.pval) { b.textContent = "..."; api("/api/validate", { id: +b.dataset.pval }).then(function (r) { showDiff((r.ok ? "VALIDADO\n" : "FALLA\n") + (r.output || r.error || "")); loadAgents(); }); }
      if (b.dataset.pap && confirm("Aplicar el parche " + b.dataset.pap + " al proyecto?")) api("/api/approve", { id: +b.dataset.pap }).then(function (r) { showDiff(r.ok ? "APLICADO" : "ERROR " + r.error); loadAgents(); });
    });
    poll();
  }

  function loadDecoys() {
    api("/api/decoys").then(function (d) {
      $("#dc-active").innerHTML = d.length ? d.map(function (x) { return '<div class="app-row"><span class="app-tag is-ok">ACTIVO ' + x.host + ":" + x.port + " // " + x.profile + '</span><button class="nc-btn app-btn-s" data-stop="' + x.port + '">detener</button></div>'; }).join("") : '<p class="app-muted">Ningún señuelo activo en esta UI.</p>';
    });
    api("/api/hits?limit=100").then(function (h) {
      $("#hits-n").textContent = h.length;
      $("#hits-tbl").innerHTML = "<tr><th>hora</th><th>origen</th><th>puerto</th><th>perfil</th><th>versión máx</th><th>sni</th><th>clase</th><th>ja3</th><th>ja4</th><th>suites débiles</th></tr>" + h.slice().reverse().map(function (x) {
        var vmap = { "0x301": "TLS 1.0", "0x302": "TLS 1.1", "0x303": "TLS 1.2", "0x304": "TLS 1.3" };
        return "<tr><td>" + new Date(x.ts * 1000).toLocaleTimeString() + "</td><td>" + esc(x.src) + "</td><td>" + x.port + "</td><td>" + esc(x.profile) + "</td><td>" + esc(vmap[x.max_version] || x.max_version || "no TLS") + "</td><td>" + esc(x.sni || "-") + "</td><td>" + (x.offers_legacy ? '<span class="app-tag is-bad">LEGACY</span> ' : "") + (x.offers_pq ? '<span class="app-tag is-ok">PQ</span>' : "") + "</td><td>" + esc(x.ja3 || "") + "</td><td>" + esc(x.ja4 || "") + "</td><td>" + esc((x.weak_suites || []).join(" ")) + "</td></tr>";
      }).join("");
    });
  }

  function initDecoys() {
    var out = function (r) { $("#dc-out").textContent = JSON.stringify(r, null, 2); loadDecoys(); };
    $("#btn-dc-start").addEventListener("click", function () { api("/api/decoy/start", { port: +$("#dc-port").value, profile: $("#dc-profile").value }).then(out); });
    $("#btn-dc-probe").addEventListener("click", function () { api("/api/decoy/probe", { port: +$("#dc-port").value, tls: $("#dc-tls").value }).then(function (r) { setTimeout(function () { out(r); }, 300); }); });
    $("#dc-active").addEventListener("click", function (e) { var b = e.target.closest("[data-stop]"); if (b) api("/api/decoy/stop", { port: +b.dataset.stop }).then(out); });
    NC.stepper($("#dc-steps"), { auto: true });
    setInterval(function () { if (!document.querySelector('[data-s="decoys"]').hidden) loadDecoys(); }, 3000);
  }

  function context() {
    var c = { pantalla: CURRENT };
    if (HS.A) { c.config_A = HS.A.read(); if (HS.A.last) c.resultado_A = { bytes: HS.A.last.bytes, rtt: HS.A.last.rtt, ms: HS.A.last.ms_total, propiedades: HS.A.last.properties, checks_fallidos: HS.A.last.checks.filter(function (x) { return !x.ok; }) }; }
    if (HS.B) { c.config_B = HS.B.read(); if (HS.B.last) c.resultado_B = { bytes: HS.B.last.bytes, rtt: HS.B.last.rtt, ms: HS.B.last.ms_total, propiedades: HS.B.last.properties }; }
    if (LAST_ATK) c.ataques = LAST_ATK;
    return c;
  }

  function md(t) {
    var parts = String(t || "").split(/```[a-z]*\n?/);
    return parts.map(function (p, i) {
      if (i % 2) return "<pre>" + esc(p) + "</pre>";
      return esc(p).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/`([^`]+)`/g, "<code>$1</code>").replace(/\n/g, "<br>");
    }).join("");
  }

  var CHAT = { id: null, since: 0, timer: null, live: null };
  var QUICK = {
    handshake: ["¿Qué diferencia hay entre A y B?", "Explícame el paso 1 del diagrama", "¿Por qué B pesa más bytes?"],
    attacks: ["¿Qué significa HNDL en un banco real?", "¿Cómo mitigo cada vulnerabilidad?", "¿Qué cambio mínimo hace segura esta config?"],
    compare: ["¿Por qué gana la primera?", "¿Qué pierdo si uso PQC puro?"],
    agents: ["¿Cómo funciona la automejora?", "¿Qué hace cada agente?"],
    decoys: ["¿Cómo leo un JA4?", "¿Esto se usa en producción?"]
  };

  function addMsg(cls, html) {
    var d = document.createElement("div"); d.className = "app-msg " + cls; d.innerHTML = html;
    $("#tutor-log").appendChild(d); $("#tutor-log").scrollTop = 1e9; return d;
  }

  function quick() { $("#tutor-quick").innerHTML = (QUICK[CURRENT] || []).map(function (q) { return '<button class="nc-btn app-btn-s" data-q="' + esc(q) + '">' + esc(q) + "</button>"; }).join(""); }

  function tutorPoll() {
    api("/api/ask/poll?chat=" + CHAT.id + "&since=" + CHAT.since).then(function (r) {
      if (r.error) return;
      CHAT.since = r.next;
      r.events.forEach(function (e) {
        if (e.kind === "text") { if (!CHAT.live) CHAT.live = addMsg("app-msg-ai", ""); CHAT.live.dataset.raw = (CHAT.live.dataset.raw || "") + e.data + "\n"; CHAT.live.innerHTML = md(CHAT.live.dataset.raw); }
        if (e.kind === "tool") { CHAT.live = null; addMsg("app-msg-tool", "&gt; ejecutando " + esc(e.data.tool) + " " + esc(JSON.stringify(e.data.input).slice(0, 160))); }
        if (e.kind === "answer") { if (!CHAT.live) addMsg("app-msg-ai", md(e.data)); CHAT.live = null; }
        if (e.kind === "error") addMsg("app-msg-err", "ERROR: " + esc(e.data));
      });
      $("#tutor-log").scrollTop = 1e9;
      $("#tutor-state").textContent = r.running ? "PENSANDO" : "LISTO";
      $("#tutor-state").classList.toggle("is-run", r.running);
      if (!r.running) { clearInterval(CHAT.timer); CHAT.timer = null; $("#tutor-send").disabled = false; }
    });
  }

  function send(q) {
    q = (q || "").trim(); if (!q || CHAT.timer) return;
    addMsg("app-msg-user", esc(q)); $("#tutor-q").value = ""; $("#tutor-send").disabled = true; CHAT.live = null;
    api("/api/ask", { question: q, context: context(), chat: CHAT.id }).then(function (r) {
      if (r.error) { addMsg("app-msg-err", esc(r.error)); $("#tutor-send").disabled = false; return; }
      if (CHAT.id !== r.chat) { CHAT.id = r.chat; CHAT.since = 0; }
      CHAT.since += 1;
      CHAT.timer = setInterval(tutorPoll, 1000);
    });
  }

  function toggleTutor(open) {
    $("#tutor").hidden = !open; $(".app-body").classList.toggle("has-tutor", open); quick();
  }

  function initTutor() {
    $("#btn-tutor").addEventListener("click", function () { toggleTutor($("#tutor").hidden); });
    $("#tutor-close").addEventListener("click", function () { toggleTutor(false); });
    $("#tutor-new").addEventListener("click", function () { CHAT = { id: null, since: 0, timer: null, live: null }; $("#tutor-log").innerHTML = ""; addMsg("app-msg-ai", "Nueva conversación."); });
    $("#tutor-send").addEventListener("click", function () { send($("#tutor-q").value); });
    $("#tutor-q").addEventListener("keydown", function (e) { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(e.target.value); } });
    $("#tutor-quick").addEventListener("click", function (e) { var b = e.target.closest("[data-q]"); if (b) send(b.dataset.q); });
    document.addEventListener("click", function (e) { if (e.target.closest("[data-go]")) setTimeout(quick, 0); });
  }

  function clock() { $("#clock").textContent = new Date().toTimeString().slice(0, 8); }

  Promise.all([api("/api/catalog"), api("/api/presets"), api("/api/knowledge"), MOBILE ? Promise.resolve({ ok: false, mobile: true }) : api("/api/engine")]).then(function (r) {
    CAT = r[0]; PRESETS = r[1]; KNOW = r[2]; r.splice(2, 1);
    if (MOBILE) {
      $("#api").hidden = true; $("#btn-tutor").hidden = true;
      document.querySelectorAll('[data-s="agents"],[data-s="decoys"]').forEach(function (e) { e.remove(); });
    } else {
      $("#api .app-dot").classList.add(r[2].ok ? "is-ok" : "is-off");
      $("#api").title = r[2].ok ? "Claude CLI " + r[2].version : "Claude CLI no encontrado";
    }
    PQX.init({
      current: function () { return CURRENT; }, know: function () { return KNOW; }, presets: function () { return PRESETS; }, HS: function () { return HS; },
      api: api, go: go, win: win, popup: popup, fname: fname, mitigate: mitigate, runPair: function (a, b) { return runPair(a, b); },
      weights: function () { return CAT && CAT.pesos_ataques; },
      setField: function (key, f, v) { HS[key].set(f, v); },
      attack: function (cfg) { go("attacks"); return ATK.write(cfg).then(function () { return ATK.run(); }); },
      openStages: function () {
        (KNOW.stages || []).forEach(function (sg) { PQX.seen("stage:" + sg.id); });
        (KNOW.stages || []).slice(0, 3).forEach(function (sg) { popup("ETAPA " + String(sg.n).padStart(2, "0") + " // " + sg.nombre.toUpperCase(), '<p class="app-pop-what">' + esc(sg.que_pasa) + '</p><dl class="app-dl"><dt>Por que importa</dt><dd>' + esc(sg.por_que) + "</dd></dl>"); });
        return Promise.resolve();
      }
    });
    rail(); initHandshake(); initAttacks();
    if (!MOBILE) { initAgents(); initDecoys(); initTutor(); }
    $("#btn-compare").addEventListener("click", runCompare);
    $("#btn-compare-clear").addEventListener("click", function () { OWN = []; $("#cmp-own").textContent = ""; });
    clock(); setInterval(clock, 1000);
    var h = location.hash.slice(1);
    go(SCREENS.some(function (s) { return s.id === h; }) ? h : "learn");
    HS.A.run().then(function () { return HS.B.run(); }).then(function () { PQX.ready(); });
  });
})();
