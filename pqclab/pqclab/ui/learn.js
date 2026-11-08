/* PQCLab // capa didáctica: lecciones, predicción, fichas de ataque, viaje del secreto,
   glosario, bitácora, comparación A vs B y progreso. app.js la inicializa con PQX.init(ctx). */
(function () {
  var C = null;
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var KEY = "pqclab.progress.v1", DKEY = "pqclab.diary.v1", PKEY = "pqclab.predict";

  /* ---------- almacenamiento (tolerante a fallos) ---------- */
  function lsGet(k, d) { try { var v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch (e) { return d; } }
  function lsSet(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }
  var P = lsGet(KEY, null) || {};
  P.flags = P.flags || {}; P.seen = P.seen || {}; P.done = P.done || {}; P.pred = P.pred || { ok: 0, total: 0 };
  var save = function () { lsSet(KEY, P); };
  var K = function () { return C.know(); };

  /* ---------- progreso ---------- */
  var lastRatio = null, activeLesson = null, booted = false;
  function refresh() { if (C && C.current() === "learn") renderLearn(); }
  function mark(f) { if (!P.flags[f]) { P.flags[f] = 1; save(); refresh(); } }
  function seen(k) { if (!P.seen[k]) { P.seen[k] = 1; save(); refresh(); } }

  function on(kind, d) {
    if (kind === "hs") {
      var pr = d.result.properties;
      if (booted) {
        mark(pr.pq_kex ? "hs_hybrid" : "hs_classic");
        if (pr.pq_auth) mark("hs_pqsig");
      }
      renderVs(); renderSecret();
    } else if (kind === "attack") {
      var by = {}; d.results.forEach(function (a) { by[a.attack] = a.success; });
      var pq = /mlkem/.test(d.config.kex);
      if (by.hndl) mark("atk_hndl_vuln"); else if (pq) mark("atk_hndl_safe");
      if (by.key_compromise) mark("atk_kc_vuln"); else if (d.config.kex !== "rsa") mark("atk_kc_safe");
      if (by.downgrade) mark("atk_dg_vuln");
      if (P.flags.mit_downgrade && by.downgrade === false) mark("atk_dg_safe");
      var vs = d.results.filter(function (a) { return a.success; }).length;
      log("ataque", "Ataque a " + cfgName(d.config), "<p>" + vs + " de " + d.results.length + " ataques tuvieron éxito: " + esc(d.results.filter(function (a) { return a.success; }).map(function (a) { return a.attack; }).join(", ") || "ninguno") + ".</p>");
    } else if (kind === "mitigate") {
      mark("mit_" + d.id); seen("atk:" + d.id);
      log("mitigación", "Mitigación aplicada: " + d.id, "<p>" + esc((K().ataques[d.id] || {}).mitigacion_txt || "") + "</p>");
    } else if (kind === "change") {
      if (d.field === "sig" && /mldsa/.test(d.value)) mark("chg_sig_pq");
    } else if (kind === "diff") {
      if (d.field === "sig" && d.d.bytes && d.d.bytes[0]) lastRatio = d.d.bytes[1] / d.d.bytes[0];
    }
  }
  function cfgName(c) { return "TLS " + c.version + " " + c.kex + " + " + c.sig + " (" + c.suite + ")"; }

  /* ---------- glosario ---------- */
  var glRe = null, glKeys = null;
  function glInit() {
    glKeys = Object.keys(K().glosario || {}).filter(function (k) { return k !== "TLS" && k !== "MAC" && k !== "IV"; }).sort(function (a, b) { return b.length - a.length; });
    if (!glKeys.length) return;
    glRe = new RegExp("(^|[^\\w-])(" + glKeys.map(function (k) { return k.replace(/[.*+?^${}()|[\]\\\-]/g, "\\$&"); }).join("|") + ")(?![\\w-])", "g");
  }
  var SKIP = { SCRIPT: 1, STYLE: 1, PRE: 1, CODE: 1, BUTTON: 1, SELECT: 1, OPTION: 1, TEXTAREA: 1, ABBR: 1, LABEL: 1, INPUT: 1, SUMMARY: 1 };
  function glossify(root) {
    if (!root) return;
    if (!glRe) { glInit(); if (!glRe) return; }
    var done = {}, nodes = [], w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
      acceptNode: function (n) {
        for (var p = n.parentNode; p && p !== root; p = p.parentNode) if (SKIP[p.nodeName] || (p.classList && p.classList.contains("nc-label"))) return NodeFilter.FILTER_REJECT;
        return glRe.test(n.nodeValue) ? (glRe.lastIndex = 0, NodeFilter.FILTER_ACCEPT) : (glRe.lastIndex = 0, NodeFilter.FILTER_REJECT);
      }
    });
    while (w.nextNode()) nodes.push(w.currentNode);
    nodes.forEach(function (n) {
      var txt = n.nodeValue, out = "", last = 0, m, hit = false;
      glRe.lastIndex = 0;
      while ((m = glRe.exec(txt))) {
        if (done[m[2]]) continue;
        done[m[2]] = 1; hit = true;
        var s = m.index + m[1].length;
        out += esc(txt.slice(last, s)) + '<abbr class="pq-gl" tabindex="0" data-t="' + esc(m[2]) + '">' + esc(m[2]) + "</abbr>";
        last = s + m[2].length;
      }
      glRe.lastIndex = 0;
      if (!hit) return;
      out += esc(txt.slice(last));
      var sp = document.createElement("span"); sp.innerHTML = out;
      n.parentNode.replaceChild(sp, n);
    });
  }
  function tipInit() {
    var tip = document.createElement("div"); tip.className = "pq-tip"; tip.hidden = true; document.body.appendChild(tip);
    var show = function (e) {
      var a = e.target.closest && e.target.closest(".pq-gl"); if (!a) return;
      var t = a.dataset.t, def = (K().glosario || {})[t]; if (!def) return;
      tip.innerHTML = "<b>" + esc(t) + "</b> " + esc(def); tip.hidden = false;
      var r = a.getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight;
      tip.style.left = Math.max(8, Math.min(window.innerWidth - w - 8, r.left)) + "px";
      tip.style.top = (r.top - h - 8 < 8 ? r.bottom + 8 : r.top - h - 8) + "px";
      seen("gl:" + t);
    };
    var hide = function (e) { if (e.target.closest && e.target.closest(".pq-gl")) tip.hidden = true; };
    document.addEventListener("mouseover", show); document.addEventListener("mouseout", hide);
    document.addEventListener("focusin", show); document.addEventListener("focusout", hide);
    document.addEventListener("click", function (e) { if (e.target.closest && e.target.closest(".pq-gl")) show(e); else tip.hidden = true; });
  }

  /* ---------- bitácora ---------- */
  var DIARY = lsGet(DKEY, []), saveT = null;
  function persistDiary() {
    clearTimeout(saveT);
    saveT = setTimeout(function () {
      DIARY.forEach(function (e) { if (e.node) { var b = e.node.querySelector(".nc-win-body"); if (b) e.html = b.innerHTML; } });
      lsSet(DKEY, DIARY.slice(-120).map(function (e) { return { t: e.t, kind: e.kind, title: e.title, html: e.html }; }));
    }, 1500);
  }
  function log(kind, title, html, node) {
    DIARY.push({ t: Date.now(), kind: kind, title: title, html: html || "", node: node || null });
    if (DIARY.length > 200) DIARY.shift();
    persistDiary();
    if (C && C.current() === "diary") renderDiary();
  }
  function logPop(title, node) { log("ficha", title, "", node); }
  function renderDiary() {
    var root = $("#diary-root"); if (!root) return;
    DIARY.forEach(function (e) { if (e.node) { var b = e.node.querySelector(".nc-win-body"); if (b) e.html = b.innerHTML; } });
    var kinds = {}; DIARY.forEach(function (e) { kinds[e.kind] = (kinds[e.kind] || 0) + 1; });
    var f = root.dataset.filter || "";
    root.innerHTML = C.win("BITACORA.LOG // " + DIARY.length + " ENTRADAS",
      '<div class="app-actions"><button class="nc-btn app-btn-s' + (f ? "" : " nc-btn-primary") + '" data-df="">todo</button>' +
      Object.keys(kinds).map(function (k) { return '<button class="nc-btn app-btn-s' + (f === k ? " nc-btn-primary" : "") + '" data-df="' + esc(k) + '">' + esc(k) + " (" + kinds[k] + ")</button>"; }).join("") +
      '<button class="nc-btn app-btn-s" data-dclear>borrar</button></div>' +
      (DIARY.length ? DIARY.slice().reverse().filter(function (e) { return !f || e.kind === f; }).map(function (e) {
        return '<details class="pq-entry"><summary><span class="nc-label">' + new Date(e.t).toLocaleTimeString() + '</span> <span class="app-tag">' + esc(e.kind) + "</span> " + esc(e.title) + '</summary><div class="pq-entry-body">' + (e.html || '<p class="app-muted">Sin detalle.</p>') + "</div></details>";
      }).join("") : '<p class="app-muted">Aún no hay nada. Cambia una opción, ejecuta un ataque o abre una ficha y quedará registrado aquí.</p>'));
    glossify(root);
  }

  /* ---------- predecir antes de ver ---------- */
  var predictOn = lsGet(PKEY, true);
  function setPredict(v) { predictOn = !!v; lsSet(PKEY, predictOn); var b = $("#btn-predict"); if (b) { b.textContent = "Predecir: " + (predictOn ? "ON" : "OFF"); b.classList.toggle("nc-btn-primary", predictOn); } }
  function ask(field, diffP, finish) {
    var pick = {}, name = C.fname(field);
    var html = '<p class="app-pop-what">Cambiaste <b>' + esc(name) + "</b>. Antes de ver el resultado, ¿qué crees que pasará?</p>" +
      '<div class="pq-q" data-qk="bytes"><span class="nc-label">1) BYTES TOTALES DEL HANDSHAKE</span><div class="app-row app-wrap">' +
      [["mas", "Más bytes"], ["igual", "Más o menos igual"], ["menos", "Menos bytes"]].map(function (o) { return '<button class="nc-btn app-btn-s" data-v="' + o[0] + '">' + o[1] + "</button>"; }).join("") + "</div></div>" +
      '<div class="pq-q" data-qk="hndl"><span class="nc-label">2) ¿QUEDA VULNERABLE A HNDL?</span><div class="app-row app-wrap">' +
      [["si", "Sí, vulnerable"], ["no", "No, resiste"]].map(function (o) { return '<button class="nc-btn app-btn-s" data-v="' + o[0] + '">' + o[1] + "</button>"; }).join("") + "</div></div>" +
      '<div class="app-row"><button class="nc-btn nc-btn-primary" data-reveal disabled>Revelar</button><button class="nc-btn app-btn-s" data-skip>Saltar</button></div>';
    var w = C.popup("PREDICE // " + name.toUpperCase(), html, "pq-ask");
    var rev = w.querySelector("[data-reveal]");
    w.addEventListener("click", function (e) {
      var b = e.target.closest("[data-v]");
      if (b) {
        var q = b.closest("[data-qk]"); pick[q.dataset.qk] = b.dataset.v;
        q.querySelectorAll("button").forEach(function (x) { x.classList.toggle("nc-btn-primary", x === b); });
        rev.disabled = !(pick.bytes && pick.hndl); return;
      }
      if (e.target.closest("[data-skip]")) { w.remove(); finish(""); return; }
      if (e.target.closest("[data-reveal]")) {
        rev.disabled = true; rev.textContent = "Midiendo...";
        diffP.then(function (d) {
          w.remove();
          if (!d || d.error) { finish(""); return; }
          var a = d.bytes[0], b2 = d.bytes[1], pct = a ? (b2 - a) / a * 100 : 0;
          var real = Math.abs(pct) < 1 ? "igual" : pct > 0 ? "mas" : "menos";
          var realH = (d.vulnerabilidades[1] || []).indexOf("hndl") >= 0 ? "si" : "no";
          var ok1 = pick.bytes === real, ok2 = pick.hndl === realH;
          P.pred.total += 2; P.pred.ok += (ok1 ? 1 : 0) + (ok2 ? 1 : 0); save(); refresh();
          var lbl = { mas: "más bytes", menos: "menos bytes", igual: "igual" };
          var out = '<div class="pq-verdict"><span class="nc-label">TU PREDICCIÓN</span>' +
            '<p class="' + (ok1 ? "pq-ok" : "pq-no") + '">' + (ok1 ? "✔" : "✘") + " Bytes: dijiste «" + lbl[pick.bytes] + "», fue «" + lbl[real] + "» (" + a + " → " + b2 + " B, " + (pct >= 0 ? "+" : "") + pct.toFixed(0) + " %).</p>" +
            '<p class="' + (ok2 ? "pq-ok" : "pq-no") + '">' + (ok2 ? "✔" : "✘") + " HNDL: dijiste «" + (pick.hndl === "si" ? "vulnerable" : "resiste") + "», ahora " + (realH === "si" ? "es vulnerable" : "resiste") + ".</p>" +
            '<p class="app-muted">Acierto acumulado: ' + P.pred.ok + " / " + P.pred.total + "</p></div>";
          finish(out);
        });
      }
    });
    return w;
  }

  /* ---------- fichas "dónde se configura" ---------- */
  var WH = [["nginx", "nginx"], ["openssl", "OpenSSL"], ["f5", "F5 BIG-IP"], ["imperva", "Imperva"], ["apic", "API Connect"]];
  function whereHtml(field, value) {
    var w = ((K().donde || {})[field] || {})[String(value)];
    if (!w) return "";
    return '<details class="pq-where"><summary class="nc-label nc-link">DÓNDE SE CONFIGURA // INVENTARIO CARAF</summary>' +
      WH.filter(function (r) { return w[r[0]]; }).map(function (r) { return '<span class="nc-label">' + r[1] + "</span><pre>" + esc(w[r[0]]) + "</pre>"; }).join("") + "</details>";
  }

  /* ---------- fichas de ataque ---------- */
  function fmtEv(v) {
    if (v === null || v === undefined) return "-";
    if (typeof v === "boolean") return v ? "sí" : "no";
    if (Array.isArray(v)) return v.map(fmtEv).join(", ") || "-";
    if (typeof v === "object") return Object.keys(v).map(function (k) { return k + "=" + fmtEv(v[k]); }).join("; ");
    var s = String(v); return s.length > 110 ? s.slice(0, 110) + "…" : s;
  }
  function attackCards(results, cfg) {
    var order = results.slice().sort(function (a, b) { return (b.success ? 1 : 0) - (a.success ? 1 : 0); });
    var W = (C.weights && C.weights()) || {};
    return order.map(function (a) {
      var k = (K().ataques || {})[a.attack] || {}, bad = a.success;
      if (bad) seen("atk:" + a.attack);
      var causa = (k.causa || []).map(function (c) {
        var cur = cfg[c[0]], hit = c[1].indexOf(cur) >= 0;
        return '<span class="app-tag ' + (hit ? "is-bad" : "is-ok") + '">' + esc(C.fname(c[0])) + " = " + esc(String(cur)) + (hit ? " ← lo habilita" : " ← no aplica") + "</span>";
      }).join(" ");
      var ev = Object.keys(a.evidence || {}).map(function (e) { return "<dt>" + esc(e.replace(/_/g, " ")) + "</dt><dd>" + esc(fmtEv(a.evidence[e])) + "</dd>"; }).join("");
      return '<details class="pq-atk ' + (bad ? "is-bad" : "is-ok") + '" data-atk="' + esc(a.attack) + '"' + (bad ? " open" : "") + ">" +
        '<summary><span class="app-tag ' + (bad ? "is-bad" : "is-ok") + '">' + (bad ? "VULNERABLE" : "RESISTE") + "</span> <b>" + esc(k.nombre || a.attack) + '</b> <small class="app-muted">' + esc(a.attack) + (W[a.attack] ? " · pesa " + W[a.attack] + " pts" : "") + "</small></summary>" +
        '<div class="pq-atk-body">' +
        '<p class="app-pop-what">' + esc(k.que_es || "") + "</p>" +
        (k.pasos ? '<span class="nc-label">CÓMO FUNCIONA</span><ol class="pq-steps">' + k.pasos.map(function (p, i) { return '<li style="--i:' + i + '"><b>' + (i + 1) + "</b><span>" + esc(p) + "</span></li>"; }).join("") + '</ol><button class="nc-btn app-btn-s" data-replay>▶ ver otra vez</button>' : "") +
        '<dl class="app-dl">' +
        (k.caso ? "<dt>Caso histórico</dt><dd><b>" + esc(k.caso.nombre) + "</b> — " + esc(k.caso.texto) + "</dd>" : "") +
        (causa ? "<dt>Qué opción lo provoca</dt><dd>" + causa + "</dd>" : "") +
        "<dt>Evidencia de esta ejecución</dt><dd><dl class=\"pq-ev\">" + ev + "</dl></dd>" +
        "<dt>Mitigación</dt><dd>" + esc(k.mitigacion_txt || a.mitigation) + "</dd></dl>" +
        (bad && k.mitigacion ? '<button class="nc-btn nc-btn-primary app-btn-s" data-mit="' + esc(a.attack) + '">Aplicar mitigación y volver a atacar</button>' : "") +
        "</div></details>";
    }).join("");
  }
  function attackInit() {
    var host = $("#atk-cards"); if (!host) return;
    host.addEventListener("click", function (e) {
      var m = e.target.closest("[data-mit]"); if (m) { m.disabled = true; m.textContent = "Aplicando..."; C.mitigate(m.dataset.mit); return; }
      var r = e.target.closest("[data-replay]");
      if (r) { var ol = r.previousElementSibling; ol.classList.remove("pq-steps"); void ol.offsetWidth; ol.classList.add("pq-steps"); }
    });
    host.addEventListener("toggle", function (e) { var d = e.target; if (d.open && d.dataset && d.dataset.atk) seen("atk:" + d.dataset.atk); }, true);
  }
  function showAttacks(results, cfg) {
    var host = $("#atk-cards"); if (!host) return;
    host.innerHTML = C.win("FICHAS_DE_ATAQUE // " + results.filter(function (a) { return a.success; }).length + " VULNERABLES DE " + results.length, '<p class="app-muted">Abre cada ficha: cómo funciona, un caso real, qué opción lo provoca y un botón que corrige la configuración y vuelve a atacar.</p>' + attackCards(results, cfg));
    glossify(host);
  }

  /* ---------- A vs B en un solo gráfico ---------- */
  function renderVs() {
    var host = $("#hs-vs"), HS = C.HS();
    if (!host || !HS.A || !HS.B || !HS.A.last || !HS.B.last) return;
    var a = HS.A.last, b = HS.B.last, names = [];
    var base = function (n) { return n.replace("(cifrado)", ""); };
    a.messages.concat(b.messages).forEach(function (m) { if (names.indexOf(base(m.name)) < 0) names.push(base(m.name)); });
    var size = function (r, n) { return r.messages.filter(function (m) { return base(m.name) === n; }).reduce(function (s, m) { return s + m.size; }, 0); };
    var max = Math.max.apply(null, names.map(function (n) { return Math.max(size(a, n), size(b, n)); }).concat([1]));
    var ta = a.bytes.total, tb = b.bytes.total, pct = ta ? (tb - ta) / ta * 100 : 0;
    var bar = function (v, cls) { return '<span class="pq-vbar"><i class="' + cls + '" style="width:' + Math.max(v ? 1 : 0, v / max * 100) + '%"></i><em>' + (v || "-") + "</em></span>"; };
    host.innerHTML = C.win("A_VS_B.CHT // BYTES POR MENSAJE",
      '<div class="app-badges"><span class="app-tag">A ' + esc(a.config.kex) + " + " + esc(a.config.sig) + ": " + ta + ' B</span><span class="app-tag">B ' + esc(b.config.kex) + " + " + esc(b.config.sig) + ": " + tb + ' B</span><span class="app-tag ' + (tb > ta ? "is-bad" : "is-ok") + '">B es ' + (tb >= ta ? "+" : "") + (tb - ta) + " B (" + (pct >= 0 ? "+" : "") + pct.toFixed(0) + " %) frente a A</span></div>" +
      '<div class="pq-vs">' + names.map(function (n) { return '<div class="pq-vrow"><span>' + esc(n) + "</span>" + bar(size(a, n), "is-a") + bar(size(b, n), "is-b") + "</div>"; }).join("") + "</div>" +
      '<p class="app-muted"><i class="pq-key is-a"></i> A &nbsp; <i class="pq-key is-b"></i> B. Mismo eje para ambas: la diferencia pre / post cuántica se ve de un vistazo.</p>');
  }

  /* ---------- viaje del secreto ---------- */
  var secretKey = "B";
  function renderSecret() {
    var host = $("#hs-secret"), HS = C.HS();
    if (!host || !HS[secretKey] || !HS[secretKey].last) return;
    var r = HS[secretKey].last, c = r.config, v13 = c.version === "1.3", pq = /mlkem/.test(c.kex);
    var sz = function (n) { var m = r.messages.filter(function (x) { return x.name.replace("(cifrado)", "") === n; })[0]; return m ? m.size : 0; };
    var enc = r.messages.filter(function (m) { return m.encrypted && m.name.indexOf("ApplicationData") < 0 && m.name.indexOf("EarlyData") < 0; }).reduce(function (s, m) { return s + m.size; }, 0);
    var N = [];
    if (v13) {
      N = [
        ["claro", "ClientHello + key_share", "El cliente adelanta su clave pública efímera (" + c.kex + "). " + sz("ClientHello") + " B en el cable; cualquiera que escuche la ve."],
        ["claro", "ServerHello + key_share", "El servidor responde con su mitad (" + sz("ServerHello") + " B). Desde aquí ambos pueden calcular lo mismo."],
        ["local", "Secreto compartido", "Cada lado lo calcula por su cuenta" + (pq ? " combinando X25519 con ML-KEM (KEM) en un solo secreto" : " con " + c.kex) + ". Jamás se transmite."],
        ["local", "HKDF-Extract → handshake_secret", "Mezcla el secreto con el resumen de los mensajes vistos hasta ServerHello."],
        ["local", "HKDF-Expand → claves de handshake", "Una clave (y un IV) por dirección: «c hs traffic» y «s hs traffic»."],
        ["cifrado", "EncryptedExtensions · Certificate · Verify · Finished", "El resto del handshake ya viaja cifrado con esas claves: " + enc + " B que un espía no puede leer."],
        ["local", "HKDF → master_secret → claves de datos", "Se deriva otra vez con el transcript completo: «c ap traffic» y «s ap traffic»."],
        ["cifrado", "ApplicationData", "La petición HTTP viaja con " + c.suite + ". Esto es lo que un atacante HNDL graba hoy."]
      ];
    } else {
      N = [
        ["claro", "ClientHello (client_random)", "32 bytes aleatorios y la lista de suites, en claro (" + sz("ClientHello") + " B)."],
        ["claro", "ServerHello + Certificate", "server_random y la cadena de certificados, ambos en claro en TLS " + c.version + " (" + sz("Certificate") + " B de certificado)."],
        ["claro", c.kex === "rsa" ? "ClientKeyExchange (secreto cifrado con RSA)" : "KeyExchange (" + c.kex + " efímero)", c.kex === "rsa" ? "El secreto viaja cifrado con la clave pública del certificado. Quien robe esa clave privada lo abre: sin PFS." : "Cada lado envía su valor público efímero; el secreto se calcula, no se envía."],
        ["local", "pre_master_secret", c.kex === "rsa" ? "El cliente lo inventa; el servidor lo descifra con su clave privada, que nunca sale del equipo." : "Se calcula en cada extremo; nunca viaja."],
        ["local", "master_secret = PRF(pre_master, randoms)", "La PRF " + (c.version === "1.2" ? "(HMAC-SHA256)" : "(MD5 + SHA-1)") + " mezcla el secreto con client_random y server_random."],
        ["local", "key_block = PRF(master, «key expansion»)", "Se expande a claves de cifrado, de integridad (MAC) e IV para cada dirección."],
        ["cifrado", "ChangeCipherSpec + Finished", "Desde aquí todo va cifrado; Finished confirma que nadie alteró el handshake."],
        ["cifrado", "ApplicationData", "La petición HTTP viaja cifrada con " + c.suite + "."]
      ];
    }
    var tag = { claro: "EN CLARO", cifrado: "CIFRADO", local: "NUNCA SALE DEL EQUIPO" };
    host.innerHTML = C.win("VIAJE_DEL_SECRETO.SYS // " + secretKey + " · TLS " + c.version + " " + c.kex,
      '<div class="app-row app-wrap"><span class="nc-label">Configuración</span><button class="nc-btn app-btn-s' + (secretKey === "A" ? " nc-btn-primary" : "") + '" data-sk="A">A</button><button class="nc-btn app-btn-s' + (secretKey === "B" ? " nc-btn-primary" : "") + '" data-sk="B">B</button><button class="nc-btn app-btn-s" data-sk-play>▶ Reproducir</button>' +
      '<span class="pq-legend"><i class="pq-z is-claro"></i> en claro <i class="pq-z is-cifrado"></i> cifrado <i class="pq-z is-local"></i> nunca sale</span></div>' +
      '<ol class="pq-secret">' + N.map(function (n, i) { return '<li class="is-' + n[0] + '" style="--i:' + i + '"><span class="pq-z-tag">' + tag[n[0]] + "</span><b>" + esc(n[1]) + "</b><span>" + esc(n[2]) + "</span></li>"; }).join("") + "</ol>" +
      '<p class="app-muted">' + (pq ? "Un espía HNDL guarda las cajas «en claro» y «cifrado». Para abrirlas necesita el secreto compartido: con X25519 solo lo calcula Shor desde los key_share; el componente ML-KEM no se lo permite." : "Un espía HNDL guarda las cajas «en claro» y «cifrado». El secreto se deduce de lo que viaja en claro con Shor" + (c.kex === "rsa" ? " (factorizando la clave RSA del certificado)." : " (resolviendo el logaritmo discreto de los key_share).")) + "</p>");
    glossify(host);
  }
  function secretInit() {
    var host = $("#hs-secret"); if (!host) return;
    host.addEventListener("click", function (e) {
      var k = e.target.closest("[data-sk]"); if (k) { secretKey = k.dataset.sk; renderSecret(); seen("viz:secreto"); return; }
      if (e.target.closest("[data-sk-play]")) { renderSecret(); seen("viz:secreto"); }
    });
  }

  /* ---------- lecciones ---------- */
  var sig65Ratio = function () { return lastRatio; };
  var LESSONS = [
    {
      id: "handshake", title: "Tu primer handshake", obj: "Ver con tus ojos cuánto pesa un handshake clásico frente a uno post-cuántico.",
      steps: [
        { t: "Ejecuta un handshake clásico (x25519).", flag: "hs_classic", doit: function () { C.go("handshake"); return C.runPair(C.presets().tls13_classic, C.presets().tls13_hybrid); } },
        { t: "Ejecuta uno híbrido con ML-KEM.", flag: "hs_hybrid", doit: function () { C.go("handshake"); return C.runPair(C.presets().tls13_classic, C.presets().tls13_hybrid); } }
      ],
      quiz: { q: "¿Cuál handshake envía más bytes en total?", opts: ["A (clásico)", "B (híbrido)", "Los mismos"],
        ans: function () { var s = C.HS(); if (!s.A.last || !s.B.last) return -1; var a = s.A.last.bytes.total, b = s.B.last.bytes.total; return a === b ? 2 : b > a ? 1 : 0; },
        why: function () { var s = C.HS(); return s.A.last && s.B.last ? "A pesó " + s.A.last.bytes.total + " B y B pesó " + s.B.last.bytes.total + " B: la clave pública de ML-KEM-768 (1184 B) y su texto cifrado (1088 B) viajan además de X25519." : ""; } }
    },
    {
      id: "etapas", title: "Las seis etapas de TLS", obj: "Entender en qué orden ocurre todo y qué protege cada etapa.",
      steps: [{ t: "Abre las seis etapas de la cadena (toca cada caja).", done: function () { return (K().stages || []).every(function (s) { return P.seen["stage:" + s.id]; }); }, prog: function () { return (K().stages || []).filter(function (s) { return P.seen["stage:" + s.id]; }).length + "/" + (K().stages || []).length; }, doit: function () { C.go("handshake"); return C.openStages(); } }],
      quiz: { q: "¿En qué etapa nace el secreto del que salen todas las claves?", opts: ["Negociación", "Intercambio de claves", "Cifrado de registros"], ans: function () { return 1; }, why: function () { return "En el intercambio de claves. Si ese secreto cae, cae todo lo que se derive de él."; } }
    },
    {
      id: "hndl", title: "HNDL: capturar hoy, descifrar mañana", obj: "Comprobar que un atacante cuántico lee tráfico grabado hoy, y que ML-KEM lo impide.",
      steps: [
        { t: "Ataca una configuración clásica (x25519).", flag: "atk_hndl_vuln", doit: function () { return C.attack(C.presets().tls13_classic); } },
        { t: "Ataca la configuración híbrida con ML-KEM.", flag: "atk_hndl_safe", doit: function () { return C.attack(C.presets().tls13_hybrid); } }
      ],
      quiz: { q: "Si x25519 cae ante Shor, ¿por qué el híbrido sigue protegiendo?", opts: ["Porque ML-KEM sigue sin romperse y el secreto exige romper ambos", "Porque x25519 tiene claves más largas en el híbrido", "Porque TLS 1.3 cifra el ClientHello"], ans: function () { return 0; }, why: function () { return "El secreto final combina los dos intercambios: basta con que uno resista."; } }
    },
    {
      id: "pfs", title: "PFS: la clave robada no abre el pasado", obj: "Ver por qué RSA sin PFS es peligroso y cómo lo evita el intercambio efímero.",
      steps: [
        { t: "Roba la clave de un servidor con RSA (legacy_tls10).", flag: "atk_kc_vuln", doit: function () { return C.attack(C.presets().legacy_tls10); } },
        { t: "Repite contra una configuración con ECDHE.", flag: "atk_kc_safe", doit: function () { return C.attack(C.presets().tls12_ecdhe); } }
      ],
      quiz: { q: "¿Por qué con ECDHE la clave robada del servidor no abre sesiones pasadas?", opts: ["El secreto de cada sesión es efímero y no deriva de la clave del certificado", "El certificado se renueva cada día", "ECDHE usa claves de 4096 bits"], ans: function () { return 0; }, why: function () { return "Eso es Perfect Forward Secrecy."; } }
    },
    {
      id: "costo", title: "El costo de las firmas post-cuánticas", obj: "Predecir el efecto de pasar la firma a ML-DSA y contrastarlo con la medición.",
      steps: [
        { t: "Con «Predecir» activado, cambia la firma del servidor de B a ML-DSA-65.", flag: "chg_sig_pq", doit: function () { setPredict(true); C.go("handshake"); C.setField("B", "sig", "mldsa65"); return Promise.resolve(); } },
        { t: "Responde la predicción y mira la medición.", done: function () { return P.pred.total >= 2; } }
      ],
      quiz: { q: "¿Cuánto crece el handshake al cambiar ECDSA por ML-DSA-65?", opts: ["Menos de un 10 %", "Entre 1,5× y 3×", "Más de 3×"],
        ans: function () { var r = sig65Ratio(); return r == null ? -1 : r < 1.1 ? 0 : r <= 3 ? 1 : 2; },
        why: function () { var r = sig65Ratio(); return r == null ? "" : "Medido: " + r.toFixed(1) + "×. Cada firma ML-DSA-65 pesa ~3.3 KB y la clave pública ~1.9 KB, frente a ~64 B y 64 B de ECDSA P-256."; } }
    },
    {
      id: "downgrade", title: "Downgrade y POODLE", obj: "Provocar un ataque de degradación y corregirlo con un clic.",
      steps: [
        { t: "Ataca un servidor que acepta TLS 1.0 sin FALLBACK_SCSV.", flag: "atk_dg_vuln", doit: function () { return C.attack({ version: "1.2", kex: "x25519", sig: "ecdsa_p256", suite: "aes_128_gcm", server_min_version: "1.0", client_min_version: "1.0", fallback_scsv: false }); } },
        { t: "Pulsa «Aplicar mitigación» en la ficha de downgrade.", flag: "atk_dg_safe", doit: function () { return C.mitigate("downgrade"); } }
      ],
      quiz: { q: "¿Qué detecta TLS_FALLBACK_SCSV?", opts: ["Que el cliente reintentó con una versión menor por un fallo forzado", "Que el certificado expiró", "Que la suite de cifrado es débil"], ans: function () { return 0; }, why: function () { return "El servidor, al ver la señal, rechaza el reintento con inappropriate_fallback."; } }
    }
  ];
  function stepDone(s) { return s.done ? s.done() : !!P.flags[s.flag]; }
  function lessonSteps(l) { return l.steps.every(stepDone); }

  function renderLearn() {
    var root = $("#learn-root"); if (!root || !K().stages) return;
    var doneN = LESSONS.filter(function (l) { return P.done[l.id]; }).length;
    if (!activeLesson || !LESSONS.some(function (l) { return l.id === activeLesson; })) {
      activeLesson = (LESSONS.filter(function (l) { return !P.done[l.id]; })[0] || LESSONS[0]).id;
    }
    var L = LESSONS.filter(function (l) { return l.id === activeLesson; })[0], ready = lessonSteps(L);
    var list = LESSONS.map(function (l, i) {
      var st = P.done[l.id] ? "is-done" : l.id === activeLesson ? "is-on" : "";
      return '<button class="pq-lesson ' + st + '" data-lesson="' + l.id + '"><b>' + String(i + 1).padStart(2, "0") + "</b><span>" + esc(l.title) + '</span><i>' + (P.done[l.id] ? "✔" : lessonSteps(l) ? "◐" : "") + "</i></button>";
    }).join("");
    var q = L.quiz, qa = q ? q.ans() : -1, answered = P.flags["q_" + L.id];
    var body = '<span class="nc-label app-eye">LECCIÓN ' + (LESSONS.indexOf(L) + 1) + " DE " + LESSONS.length + '</span><h2 class="pq-h">' + esc(L.title) + '</h2><p class="app-pop-what"><b>Objetivo:</b> ' + esc(L.obj) + "</p>" +
      '<ol class="pq-todo">' + L.steps.map(function (s) {
        var d = stepDone(s);
        return '<li class="' + (d ? "is-done" : "") + '"><i>' + (d ? "✔" : "○") + "</i><span>" + esc(s.t) + (s.prog ? ' <small class="app-muted">' + esc(s.prog()) + "</small>" : "") + "</span>" + (s.doit && !d ? '<button class="nc-btn app-btn-s" data-do="' + L.steps.indexOf(s) + '">Hazlo por mí</button>' : "") + "</li>";
      }).join("") + "</ol>";
    if (q) {
      body += '<div class="pq-quiz' + (ready ? "" : " is-locked") + '"><span class="nc-label">COMPRUEBA QUE ENTENDISTE</span><p class="app-pop-what">' + esc(q.q) + "</p>" +
        (ready ? "" : '<p class="app-muted">Completa los pasos para desbloquear la pregunta.</p>') +
        '<div class="pq-opts">' + q.opts.map(function (o, i) { return '<button class="nc-btn" data-opt="' + i + '"' + (ready ? "" : " disabled") + ">" + esc(o) + "</button>"; }).join("") + "</div>" +
        (P.done[L.id] ? '<p class="pq-ok">✔ Lección completada. ' + esc(q.why()) + "</p>" : "") + "</div>";
    }
    root.innerHTML = C.win("RUTA_GUIADA.SYS // " + doneN + "/" + LESSONS.length + " LECCIONES",
      '<div class="pq-prog"><i style="width:' + (doneN / LESSONS.length * 100) + '%"></i></div><div class="pq-learn"><div class="pq-list">' + list + '</div><div class="pq-lbody">' + body + "</div></div>") +
      '<div class="app-gap">' + C.win("MAPA_DE_CONCEPTOS.MAP", mapHtml()) + "</div>";
    glossify(root);
  }
  function mapHtml() {
    var kn = K(), cells = function (title, items) {
      var n = items.filter(function (i) { return P.seen[i[0]]; }).length;
      return '<div class="pq-maprow"><span class="nc-label">' + esc(title) + " " + n + "/" + items.length + "</span><div>" + items.map(function (i) { return '<span class="pq-cell' + (P.seen[i[0]] ? " is-on" : "") + '" title="' + esc(i[1]) + '">' + esc(i[1]) + "</span>"; }).join("") + "</div></div>";
    };
    var rows = cells("Etapas", (kn.stages || []).map(function (s) { return ["stage:" + s.id, s.nombre]; }));
    Object.keys(kn.options || {}).forEach(function (f) {
      rows += cells(C.fname(f), Object.keys(kn.options[f]).map(function (v) { return ["opt:" + f + ":" + v, v]; }));
    });
    rows += cells("Ataques", Object.keys(kn.ataques || {}).map(function (a) { return ["atk:" + a, a]; }));
    rows += cells("Visualizaciones", [["viz:secreto", "viaje del secreto"]]);
    var all = 0, got = 0; Object.keys(P.seen).forEach(function (k) { if (k.indexOf("gl:") !== 0) got++; });
    all = (kn.stages || []).length + Object.keys(kn.options || {}).reduce(function (s, f) { return s + Object.keys(kn.options[f]).length; }, 0) + Object.keys(kn.ataques || {}).length + 1;
    return '<p class="app-pop-what">Has visto <b>' + Math.min(got, all) + " de " + all + "</b> conceptos" + (P.pred.total ? ". Predicciones acertadas: <b>" + P.pred.ok + " de " + P.pred.total + "</b>" : "") + ". Cada casilla se ilumina cuando abres su ficha, etapa o ataque.</p>" + rows;
  }
  function learnInit() {
    var root = $("#learn-root"); if (!root) return;
    root.addEventListener("click", function (e) {
      var l = e.target.closest("[data-lesson]"); if (l) { activeLesson = l.dataset.lesson; renderLearn(); return; }
      var d = e.target.closest("[data-do]");
      if (d) { var L = LESSONS.filter(function (x) { return x.id === activeLesson; })[0], s = L.steps[+d.dataset.do]; d.disabled = true; d.textContent = "Trabajando..."; Promise.resolve(s.doit()).then(function () { C.go("learn"); renderLearn(); }); return; }
      var o = e.target.closest("[data-opt]");
      if (o) {
        var L2 = LESSONS.filter(function (x) { return x.id === activeLesson; })[0], a = L2.quiz.ans(), pick = +o.dataset.opt;
        if (a < 0) { return; }
        root.querySelectorAll("[data-opt]").forEach(function (b, i) { b.classList.toggle("is-right", i === a && pick === a); b.classList.toggle("is-wrong", i === pick && pick !== a); });
        if (pick === a) { P.done[L2.id] = 1; mark("q_" + L2.id); save(); log("lección", "Lección completada: " + L2.title, "<p>" + esc(L2.quiz.why()) + "</p>"); renderLearn(); }
        else { var n = root.querySelector(".pq-quiz"); if (n && !n.querySelector(".pq-no")) n.insertAdjacentHTML("beforeend", '<p class="pq-no">✘ Todavía no. Vuelve a mirar el resultado y prueba otra vez.</p>'); }
      }
    });
  }

  /* ---------- inicio ---------- */
  function init(ctx) {
    C = ctx;
    tipInit(); learnInit(); attackInit(); secretInit();
    setPredict(predictOn);
    var b = $("#btn-predict"); if (b) b.addEventListener("click", function () { setPredict(!predictOn); });
    var dr = $("#diary-root");
    if (dr) dr.addEventListener("click", function (e) {
      var f = e.target.closest("[data-df]"); if (f) { dr.dataset.filter = f.dataset.df; renderDiary(); return; }
      if (e.target.closest("[data-dclear]")) { DIARY.length = 0; persistDiary(); renderDiary(); }
    });
    document.querySelectorAll(".app-lead").forEach(glossify);
  }
  function enter(id) { if (id === "learn") renderLearn(); if (id === "diary") renderDiary(); }

  window.PQX = {
    init: init, ready: function () { booted = true; refresh(); }, on: on, seen: seen, mark: mark, log: log, logPop: logPop, glossify: glossify, enter: enter,
    predictOn: function () { return predictOn; }, ask: ask, whereHtml: whereHtml, showAttacks: showAttacks,
    renderVs: renderVs, renderSecret: renderSecret, lessons: LESSONS
  };
})();
