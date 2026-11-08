import copy
import hashlib
import os
import time

from cryptography.hazmat.primitives.asymmetric import padding

from .primitives import (
    CLASSIC_KEX, KEX, QVAULT, SIGS, SUITE_IDS, SUITES, RecordLayer, derive_secret, expand_label,
    hkdf_extract, hsmsg, prf, u8, u16, v8, v16, v24,
)

VERSIONS = ["1.0", "1.1", "1.2", "1.3"]
VCODE = {"1.0": 0x0301, "1.1": 0x0302, "1.2": 0x0303, "1.3": 0x0304}
X509_OVERHEAD = 320
DOWNGRADE_SENTINEL = b"DOWNGRD\x01"
APP_DATA = b"GET /cuenta HTTP/1.1\r\nHost: banco.lab\r\nAuthorization: Bearer secreto-lab\r\n\r\n"

DEFAULTS = {
    "version": "1.3",
    "kex": "x25519",
    "sig": "ecdsa_p256",
    "ca_sig": None,
    "suite": "aes_128_gcm",
    "mtls": False,
    "early_data": False,
    "anti_replay": True,
    "server_min_version": "1.2",
    "client_min_version": "1.2",
    "fallback_scsv": True,
    "verify_cert": True,
    "constant_time_rsa": True,
    "fresh_pki": False,
}

SCORE_WEIGHTS = {
    "attacks": {
        "hndl": 30, "key_compromise": 15, "downgrade": 20, "beast": 10, "sweet32": 10, "rc4_bias": 15,
        "bleichenbacher": 20, "replay_0rtt": 8, "cert_tamper": 25, "quantum_impersonation": 10,
        "amplification": 3, "middlebox_fragmentation": 3,
    },
    "total": {"security": 0.6, "performance": 0.2, "compatibility": 0.2},
    "compat_kex": {
        "x25519": 100, "secp256r1": 100, "secp384r1": 95, "x25519mlkem768": 90, "secp256r1mlkem768": 70,
        "secp384r1mlkem1024": 55, "mlkem512": 30, "mlkem768": 35, "mlkem1024": 35, "rsa": 60,
    },
    "compat_sig": {
        "ecdsa_p256": 100, "rsa_pss_2048": 100, "rsa_pss_3072": 95, "rsa_pkcs1_2048": 80, "ed25519": 70,
        "mldsa44": 20, "mldsa65": 20, "mldsa87": 15, "ecdsa_p256_mldsa65": 15,
    },
    "compat_version": {"1.0": 5, "1.1": 10, "1.2": 95, "1.3": 100},
}

_PKI = {}
_SCORE_CACHE = {}


def catalog():
    return {
        "versions": VERSIONS,
        "kex": ["rsa"] + list(KEX),
        "sig": list(SIGS),
        "suite": list(SUITES),
        "flags": {k: v for k, v in DEFAULTS.items() if k not in ("version", "kex", "sig", "suite", "ca_sig")},
        "attacks": list(SCORE_WEIGHTS["attacks"]),
        "pesos_ataques": dict(SCORE_WEIGHTS["attacks"]),
        "rules": [r["regla"] for r in RULES],
    }


def _pq_sig(c):
    return SIGS[c["sig"]].kind in ("mldsa", "composite") or SIGS[c["ca_sig"]].kind in ("mldsa", "composite")


def _v(c):
    return VERSIONS.index(c["version"])


def _fix_version(target):
    return lambda c, ch: {"version": target}


RULES = [
    {"code": "RSA_KEX_SIN_13", "fields": ["kex", "version"], "test": lambda c: c["kex"] == "rsa" and c["version"] == "1.3",
     "regla": "El intercambio RSA no existe en TLS 1.3.", "por_que": "TLS 1.3 elimino RSA como intercambio porque no da PFS: robar la clave del servidor abre todas las sesiones pasadas.",
     "fix": lambda c, ch: {"kex": "x25519"} if ch == "version" else {"version": "1.2"}},
    {"code": "RSA_KEX_CERT_RSA", "fields": ["kex", "sig"], "test": lambda c: c["kex"] == "rsa" and c["sig"] != "rsa_pkcs1_2048",
     "regla": "El intercambio RSA necesita un certificado RSA PKCS#1.", "por_que": "El cliente cifra el secreto con la clave publica del certificado; solo RSA puede cifrar, ECDSA o ML-DSA solo firman.",
     "fix": lambda c, ch: {"sig": "rsa_pkcs1_2048", "ca_sig": "rsa_pkcs1_2048"} if ch == "kex" else {"kex": "x25519"}},
    {"code": "PQ_KEX_SOLO_13", "fields": ["kex", "version"], "test": lambda c: c["kex"] in KEX and KEX[c["kex"]].pq and c["version"] != "1.3",
     "regla": "ML-KEM y los hibridos solo existen en TLS 1.3.", "por_que": "Se negocian con la extension key_share, que solo existe en TLS 1.3. En 1.2 no hay donde enviarlos.",
     "fix": lambda c, ch: {"kex": "x25519"} if ch == "version" else {"version": "1.3"}},
    {"code": "PQ_FIRMA_SOLO_13", "fields": ["sig", "ca_sig", "version"], "test": lambda c: _pq_sig(c) and c["version"] != "1.3",
     "regla": "Las firmas ML-DSA y compuestas solo estan definidas para TLS 1.3.", "por_que": "Los codigos de firma ML-DSA (0x0904-0x0906) solo se registraron para TLS 1.3.",
     "fix": lambda c, ch: {"sig": "ecdsa_p256", "ca_sig": "ecdsa_p256"} if ch == "version" else {"version": "1.3"}},
    {"code": "TLS13_SOLO_AEAD", "fields": ["suite", "version"], "test": lambda c: c["version"] == "1.3" and SUITES[c["suite"]]["type"] != "aead",
     "regla": "TLS 1.3 solo permite cifrados AEAD (GCM o ChaCha20-Poly1305).", "por_que": "CBC y RC4 causaron BEAST, Lucky13, POODLE y sesgos RC4. TLS 1.3 los prohibio.",
     "fix": lambda c, ch: {"suite": "aes_128_gcm"} if ch == "version" else {"version": "1.2"}},
    {"code": "TLS13_SIN_PKCS1", "fields": ["sig", "version"], "test": lambda c: c["version"] == "1.3" and SIGS[c["sig"]].kind == "rsa_pkcs1",
     "regla": "TLS 1.3 no admite RSA PKCS#1 v1.5 para firmar el handshake.", "por_que": "PKCS#1 v1.5 es fragil frente a ataques de relleno; 1.3 exige RSA-PSS.",
     "fix": lambda c, ch: {"sig": "rsa_pss_2048"} if ch == "version" else {"version": "1.2"}},
    {"code": "AEAD_DESDE_12", "fields": ["suite", "version"], "test": lambda c: c["version"] in ("1.0", "1.1") and SUITES[c["suite"]]["type"] == "aead",
     "regla": "GCM y ChaCha20 aparecen recien en TLS 1.2.", "por_que": "TLS 1.0 y 1.1 no tienen formato de registro para cifrado autenticado.",
     "fix": lambda c, ch: {"suite": "aes_128_cbc_sha"} if ch == "version" else {"version": "1.2"}},
    {"code": "PSS_ED_DESDE_12", "fields": ["sig", "ca_sig", "version"], "test": lambda c: c["version"] in ("1.0", "1.1") and (SIGS[c["sig"]].kind in ("rsa_pss", "ed25519") or SIGS[c["ca_sig"]].kind in ("rsa_pss", "ed25519")),
     "regla": "RSA-PSS y Ed25519 requieren TLS 1.2 o superior.", "por_que": "TLS 1.0 y 1.1 no negocian algoritmos de firma; solo conocen RSA PKCS#1 y ECDSA.",
     "fix": lambda c, ch: ({"sig": "rsa_pkcs1_2048", "ca_sig": "rsa_pkcs1_2048"} if SIGS[c["sig"]].kind.startswith("rsa") else {"sig": "ecdsa_p256", "ca_sig": "ecdsa_p256"}) if ch == "version" else {"version": "1.2"}},
    {"code": "EARLY_SOLO_13", "fields": ["early_data", "version"], "test": lambda c: c["early_data"] and c["version"] != "1.3",
     "regla": "0-RTT solo existe en TLS 1.3.", "por_que": "Depende de la reanudacion con PSK de TLS 1.3.",
     "fix": lambda c, ch: {"early_data": False} if ch == "version" else {"version": "1.3"}},
    {"code": "MIN_SERVIDOR", "fields": ["server_min_version", "version"], "test": lambda c: VERSIONS.index(c["server_min_version"]) > _v(c),
     "regla": "La version minima del servidor no puede superar la version negociada.", "por_que": "El servidor rechazaria su propia version.",
     "fix": lambda c, ch: {"server_min_version": c["version"]} if ch == "version" else {"version": c["server_min_version"]}},
    {"code": "MIN_CLIENTE", "fields": ["client_min_version", "version"], "test": lambda c: VERSIONS.index(c["client_min_version"]) > _v(c),
     "regla": "La version minima del cliente no puede superar la version negociada.", "por_que": "El cliente rechazaria su propia version.",
     "fix": lambda c, ch: {"client_min_version": c["version"]} if ch == "version" else {"version": c["client_min_version"]}},
]

FIELD_VALUES = None


def field_values():
    return {"version": VERSIONS, "kex": ["rsa"] + list(KEX), "sig": list(SIGS), "ca_sig": list(SIGS), "suite": list(SUITES),
            "server_min_version": VERSIONS, "client_min_version": VERSIONS,
            **{k: [True, False] for k in ("mtls", "early_data", "anti_replay", "fallback_scsv", "verify_cert", "constant_time_rsa")}}


def _base(cfg):
    c = dict(DEFAULTS)
    c.update({k: v for k, v in (cfg or {}).items() if v is not None})
    c["ca_sig"] = c["ca_sig"] or c["sig"]
    for k in ("server_min_version", "client_min_version"):
        if k not in (cfg or {}) and c["version"] in VERSIONS and VERSIONS.index(c[k]) > VERSIONS.index(c["version"]):
            c[k] = c["version"]
    return c


def violations(cfg):
    c = _base(cfg)
    fv = field_values()
    bad = [f"{k}={c[k]} no existe" for k in ("version", "kex", "sig", "ca_sig", "suite", "server_min_version", "client_min_version") if c[k] not in fv[k]]
    if bad:
        return [{"code": "VALOR_INVALIDO", "fields": [], "regla": "; ".join(bad), "por_que": "Valor fuera del catalogo."}]
    return [{k: r[k] for k in ("code", "fields", "regla", "por_que")} for r in RULES if r["test"](c)]


def options(cfg):
    c = _base(cfg)
    out = {}
    for f, vals in field_values().items():
        lst = []
        for v in vals:
            t = dict(c, **{f: v})
            if f == "sig" and c.get("ca_sig") == c.get("sig"):
                t["ca_sig"] = v
            why = [r["regla"] for r in RULES if f in r["fields"] and r["test"](t)]
            lst.append({"value": v, "ok": not why or f == "version", "motivos": why})
        out[f] = lst
    return out


def adjust(cfg, changed):
    c = _base(cfg)
    cambios = []
    for _ in range(8):
        hit = next((r for r in RULES if r["test"](c)), None)
        if not hit:
            break
        fix = hit["fix"](c, changed)
        for k, v in fix.items():
            if c.get(k) != v:
                cambios.append({"campo": k, "antes": c.get(k), "despues": v, "regla": hit["regla"], "por_que": hit["por_que"]})
                c[k] = v
    if any(r["test"](c) for r in RULES):
        return _base(cfg), [{"campo": changed, "antes": None, "despues": None, "regla": "Combinacion imposible.", "por_que": "No existe una configuracion valida con ese valor y el resto de campos actuales."}]
    return c, cambios


def irrelevant(cfg):
    c = _base(cfg)
    out = {}
    if c["kex"] != "rsa":
        out["constant_time_rsa"] = "Sin efecto: solo importa con intercambio RSA."
    if not c["early_data"]:
        out["anti_replay"] = "Sin efecto: 0-RTT esta desactivado."
    if c["version"] == "1.3":
        out["fallback_scsv"] = "En TLS 1.3 el centinela DOWNGRD del ServerHello cumple esta funcion."
    if c["version"] == c["server_min_version"] == c["client_min_version"]:
        out.setdefault("fallback_scsv", "Sin efecto: no hay version inferior a la que bajar.")
    return out


def normalize(cfg):
    c = _base(cfg)
    v = violations(c)
    if v:
        raise ValueError("; ".join(x["regla"] for x in v))
    return c


def _cert(subject, alg, issuer, issuer_alg, issuer_sk, sk_pk=None):
    sk, pkb = sk_pk or alg.keygen()
    tbs = v16(subject.encode()) + v16(issuer.encode()) + u16(alg.scheme) + v24(pkb) + b"\x30" * X509_OVERHEAD
    sig = issuer_alg.sign(issuer_sk if issuer_sk is not None else sk, tbs)
    der = v24(tbs) + u16(issuer_alg.scheme) + v24(sig)
    return {"subject": subject, "sk": sk, "pkb": pkb, "tbs": tbs, "sig": sig, "der": der, "alg": alg, "issuer_alg": issuer_alg}


def pki(sig, ca_sig, fresh=False):
    key = (sig, ca_sig)
    if key in _PKI and not fresh:
        return _PKI[key]
    ca, leaf_alg = SIGS[ca_sig], SIGS[sig]
    root_kp = ca.keygen()
    root = _cert("Root CA Lab", ca, "Root CA Lab", ca, root_kp[0], root_kp)
    inter = _cert("Intermediate CA Lab", ca, root["subject"], ca, root["sk"])
    leaf = _cert("banco.lab", leaf_alg, inter["subject"], ca, inter["sk"])
    client = _cert("cliente.lab", leaf_alg, inter["subject"], ca, inter["sk"])
    _PKI[key] = {"root": root, "inter": inter, "leaf": leaf, "client": client}
    return _PKI[key]


def parse_cert(der):
    n = int.from_bytes(der[:3], "big")
    tbs = der[3:3 + n]
    rest = der[3 + n:]
    scheme = int.from_bytes(rest[:2], "big")
    sig = rest[5:5 + int.from_bytes(rest[2:5], "big")]
    i = 0
    subj_len = int.from_bytes(tbs[i:i + 2], "big")
    subject = tbs[2:2 + subj_len].decode()
    i = 2 + subj_len
    iss_len = int.from_bytes(tbs[i:i + 2], "big")
    i += 2 + iss_len
    alg_scheme = int.from_bytes(tbs[i:i + 2], "big")
    i += 2
    pk_len = int.from_bytes(tbs[i:i + 3], "big")
    pkb = tbs[i + 3:i + 3 + pk_len]
    return {"tbs": tbs, "sig": sig, "scheme": scheme, "subject": subject, "alg_scheme": alg_scheme, "pkb": pkb}


def verify_chain(chain_der, root, leaf_alg, ca_alg):
    steps = []
    issuer_pk = ca_alg.load_pk(root["pkb"])
    for der, alg in zip(reversed(chain_der), [ca_alg, leaf_alg]):
        p = parse_cert(der)
        ok = ca_alg.verify(issuer_pk, p["tbs"], p["sig"])
        steps.append({"subject": p["subject"], "firma_valida": ok})
        if not ok:
            return False, steps, None
        issuer_pk = alg.load_pk(p["pkb"])
    return True, steps, issuer_pk


def _suite_family(c):
    if c["version"] == "1.3":
        return "1.3"
    if c["kex"] == "rsa":
        return "rsa"
    return "ecdhe_ecdsa" if SIGS[c["sig"]].kind in ("ecdsa", "ed25519") else "ecdhe_rsa"


def suite_id(c):
    return SUITE_IDS.get((_suite_family(c), c["suite"]), 0xFFFF)


def keys12(version, suite, pms, cr, sr):
    s = SUITES[suite]
    h = s["hash"]
    master = prf(version, pms, b"master secret", cr + sr, 48, h)
    mac = s["mac"] if s["type"] != "aead" else 0
    if s["type"] == "aead":
        ivl = 4 if s["impl"].__name__ == "AESGCM" else 12
    elif s["type"] == "cbc":
        ivl = s["block"]
    else:
        ivl = 0
    n = 2 * (mac + s["key"] + ivl)
    kb = prf(version, master, b"key expansion", sr + cr, n, h)
    o = 0
    out = {}
    for name, ln in (("cmac", mac), ("smac", mac), ("ckey", s["key"]), ("skey", s["key"]), ("civ", ivl), ("siv", ivl)):
        out[name] = kb[o:o + ln]
        o += ln
    out["master"] = master
    return out


def layers12(version, suite, k):
    return (RecordLayer(version, suite, k["ckey"], k["civ"], k["cmac"]), RecordLayer(version, suite, k["skey"], k["siv"], k["smac"]))


def keys13_hs(suite, shared, th1):
    h = SUITES[suite]["hash"]
    hl = h().digest_size
    early = hkdf_extract(h, b"", b"\x00" * hl)
    hs = hkdf_extract(h, derive_secret(h, early, b"derived", b""), shared)
    c_hs = derive_secret(h, hs, b"c hs traffic", th1)
    s_hs = derive_secret(h, hs, b"s hs traffic", th1)
    master = hkdf_extract(h, derive_secret(h, hs, b"derived", b""), b"\x00" * hl)
    return {"c_hs": c_hs, "s_hs": s_hs, "master": master}


def keys13_ap(suite, master, th2):
    h = SUITES[suite]["hash"]
    return {"c_ap": derive_secret(h, master, b"c ap traffic", th2), "s_ap": derive_secret(h, master, b"s ap traffic", th2)}


def layer13(suite, secret):
    h = SUITES[suite]["hash"]
    k = SUITES[suite]["key"]
    return RecordLayer("1.3", suite, expand_label(h, secret, b"key", b"", k), expand_label(h, secret, b"iv", b"", 12))


def finished13(suite, base, transcript):
    import hmac as _h
    h = SUITES[suite]["hash"]
    fk = expand_label(h, base, b"finished", b"", h().digest_size)
    return _h.new(fk, h(transcript).digest(), h).digest()


def finished12(version, suite, master, label, transcript):
    if version in ("1.0", "1.1"):
        th = hashlib.md5(transcript).digest() + hashlib.sha1(transcript).digest()
    else:
        th = SUITES[suite]["hash"](transcript).digest()
    return prf(version, master, label, th, 12, SUITES[suite]["hash"])


class Trace:
    def __init__(self):
        self.msgs = []
        self.t = {}

    def add(self, d, name, raw, fields=None, encrypted=False):
        self.msgs.append({"dir": d, "name": name, "size": len(raw) + (0 if encrypted else 5), "encrypted": encrypted, "hex": raw[:48].hex(), "fields": fields or {}})

    def time(self, k, t0):
        self.t[k] = round(self.t.get(k, 0) + (time.perf_counter() - t0) * 1000, 3)


def _ext(t, data):
    return u16(t) + v16(data)


def simulate(cfg):
    c = normalize(cfg)
    if c["version"] == "1.3":
        return _sim13(c)
    return _sim12(c)


def _sim12(c):
    v, suite = c["version"], c["suite"]
    tr = Trace()
    t0 = time.perf_counter()
    P = pki(c["sig"], c["ca_sig"], c["fresh_pki"])
    tr.time("pki", t0)
    leaf_alg, ca_alg = SIGS[c["sig"]], SIGS[c["ca_sig"]]
    cr, sr = os.urandom(32), os.urandom(32)
    sid = suite_id(c)
    suites = u16(sid) + (u16(0x5600) if c["fallback_scsv"] else b"")
    exts = _ext(0, v16(u8(0) + v16(b"banco.lab")))
    if c["kex"] != "rsa":
        exts += _ext(10, v16(u16(KEX[c["kex"]].group))) + _ext(11, v8(b"\x00"))
    if v == "1.2":
        exts += _ext(13, v16(u16(leaf_alg.scheme)))
    ch = hsmsg(1, u16(VCODE[v]) + cr + v8(b"") + v16(suites) + v8(b"\x00") + v16(exts))
    tr.add("C->S", "ClientHello", ch, {"version": v, "cipher_suite": hex(sid), "client_random": cr.hex(), "fallback_scsv": c["fallback_scsv"]})
    sh = hsmsg(2, u16(VCODE[v]) + sr + v8(os.urandom(32)) + u16(sid) + u8(0) + v16(b""))
    tr.add("S->C", "ServerHello", sh, {"server_random": sr.hex(), "cipher_suite": hex(sid)})
    chain = [P["leaf"]["der"], P["inter"]["der"]]
    cert = hsmsg(11, v24(b"".join(v24(d) for d in chain)))
    tr.add("S->C", "Certificate", cert, {"cadena": ["banco.lab", "Intermediate CA Lab"], "alg_hoja": c["sig"], "alg_ca": c["ca_sig"], "bytes_cadena": len(cert)})
    hs_msgs = ch + sh + cert
    checks = []
    t0 = time.perf_counter()
    ok, steps, leaf_pk = verify_chain(chain, P["root"], leaf_alg, ca_alg)
    tr.time("verify_chain", t0)
    checks.append({"paso": "verificacion_cadena", "ok": ok, "detalle": steps})
    capture = {"version": v, "suite": suite, "kex": c["kex"], "cr": cr, "sr": sr}
    if c["kex"] == "rsa":
        ske = b""
        pms = u16(VCODE[v]) + os.urandom(46)
        t0 = time.perf_counter()
        enc = leaf_pk.encrypt(pms, padding.PKCS1v15())
        tr.time("kex", t0)
        cke = hsmsg(16, v16(enc))
        capture.update({"cke": enc, "server_pkb": P["leaf"]["pkb"]})
        t0 = time.perf_counter()
        server_pms = P["leaf"]["sk"].decrypt(enc, padding.PKCS1v15())
        tr.time("kex", t0)
        client_pms = pms
    else:
        kex = KEX[c["kex"]]
        t0 = time.perf_counter()
        cst, cshare = kex.client()
        sshare, server_pms = kex.server(cshare)
        tr.time("kex", t0)
        params = u8(3) + u16(kex.group) + v8(sshare)
        t0 = time.perf_counter()
        sig = leaf_alg.sign(P["leaf"]["sk"], cr + sr + params)
        tr.time("sign", t0)
        ske = hsmsg(12, params + (u16(leaf_alg.scheme) if v == "1.2" else b"") + v16(sig))
        tr.add("S->C", "ServerKeyExchange", ske, {"grupo": c["kex"], "share_servidor_bytes": len(sshare), "firma": c["sig"]})
        hs_msgs += ske
        t0 = time.perf_counter()
        ok_ske = leaf_alg.verify(leaf_pk, cr + sr + params, sig) if leaf_pk is not None else False
        tr.time("verify_sig", t0)
        checks.append({"paso": "firma_ServerKeyExchange", "ok": ok_ske})
        t0 = time.perf_counter()
        client_pms = kex.finish(cst, sshare)
        tr.time("kex", t0)
        cke = hsmsg(16, v8(cshare))
        capture.update({"cshare": cshare, "sshare": sshare})
    if c["mtls"]:
        creq = hsmsg(13, v8(b"\x01\x40") + v16(u16(leaf_alg.scheme)) + v16(b""))
        tr.add("S->C", "CertificateRequest", creq)
        hs_msgs += creq
    shd = hsmsg(14, b"")
    tr.add("S->C", "ServerHelloDone", shd)
    hs_msgs += shd
    if c["mtls"]:
        ccert = hsmsg(11, v24(v24(P["client"]["der"]) + v24(P["inter"]["der"])))
        tr.add("C->S", "Certificate(cliente)", ccert)
        hs_msgs += ccert
    tr.add("C->S", "ClientKeyExchange", cke, {"tipo": "RSA-encrypted PMS" if c["kex"] == "rsa" else "ECDHE share"})
    hs_msgs += cke
    if c["mtls"]:
        cv_sig = leaf_alg.sign(P["client"]["sk"], hs_msgs)
        cv = hsmsg(15, (u16(leaf_alg.scheme) if v == "1.2" else b"") + v16(cv_sig))
        tr.add("C->S", "CertificateVerify(cliente)", cv)
        ok_cv = leaf_alg.verify(leaf_alg.load_pk(P["client"]["pkb"]), hs_msgs, cv_sig)
        checks.append({"paso": "CertificateVerify_cliente", "ok": ok_cv})
        hs_msgs += cv
    checks.append({"paso": "secreto_compartido_igual", "ok": client_pms == server_pms})
    t0 = time.perf_counter()
    k = keys12(v, suite, client_pms, cr, sr)
    tr.time("kdf", t0)
    cw, sw = layers12(v, suite, k)
    sk_ = keys12(v, suite, server_pms, cr, sr)
    cr_layer, sr_layer = layers12(v, suite, sk_)
    tr.add("C->S", "ChangeCipherSpec", b"\x01")
    cfin = hsmsg(20, finished12(v, suite, k["master"], b"client finished", hs_msgs))
    rec_cfin = cw.encrypt(cfin, 22)
    tr.add("C->S", "Finished(cifrado)", rec_cfin, {"verify_data": cfin[4:].hex()}, True)
    got = cr_layer.decrypt(rec_cfin)
    checks.append({"paso": "Finished_cliente", "ok": got == hsmsg(20, finished12(v, suite, sk_["master"], b"client finished", hs_msgs))})
    hs_msgs += cfin
    tr.add("S->C", "ChangeCipherSpec", b"\x01")
    sfin = hsmsg(20, finished12(v, suite, sk_["master"], b"server finished", hs_msgs))
    rec_sfin = layers12(v, suite, sk_)[1].encrypt(sfin, 22)
    tr.add("S->C", "Finished(cifrado)", rec_sfin, {}, True)
    rec_app = cw.encrypt(APP_DATA, 23)
    rec_app2 = cw.encrypt(APP_DATA, 23)
    tr.add("C->S", "ApplicationData", rec_app, {"bytes_plano": len(APP_DATA)}, True)
    ok_app = cr_layer.decrypt(rec_app) == APP_DATA
    checks.append({"paso": "datos_aplicacion", "ok": ok_app})
    capture.update({"records": [rec_cfin, rec_app, rec_app2], "cbc_trace": cw.trace, "app_index": 1})
    keylog = [f"CLIENT_RANDOM {cr.hex()} {k['master'].hex()}"]
    return _result(c, tr, checks, capture, keylog, 2)


def _sim13(c):
    suite = c["suite"]
    h = SUITES[suite]["hash"]
    tr = Trace()
    t0 = time.perf_counter()
    P = pki(c["sig"], c["ca_sig"], c["fresh_pki"])
    tr.time("pki", t0)
    leaf_alg, ca_alg = SIGS[c["sig"]], SIGS[c["ca_sig"]]
    kex = KEX[c["kex"]]
    cr, sr = os.urandom(32), os.urandom(32)
    t0 = time.perf_counter()
    cst, cshare = kex.client()
    tr.time("kex", t0)
    sid = suite_id(c)
    vers = [x for x in VERSIONS if VERSIONS.index(x) >= VERSIONS.index(c["client_min_version"])]
    exts = _ext(0, v16(u8(0) + v16(b"banco.lab")))
    exts += _ext(43, v8(b"".join(u16(VCODE[x]) for x in reversed(vers))))
    exts += _ext(10, v16(u16(kex.group)))
    exts += _ext(13, v16(u16(leaf_alg.scheme)))
    exts += _ext(51, v16(u16(kex.group) + v16(cshare)))
    if c["early_data"]:
        exts += _ext(42, b"")
    ch = hsmsg(1, u16(0x0303) + cr + v8(os.urandom(32)) + v16(u16(sid)) + v8(b"\x00") + v16(exts))
    tr.add("C->S", "ClientHello", ch, {"supported_versions": vers, "key_share": c["kex"], "share_bytes": len(cshare), "client_random": cr.hex(), "bytes": len(ch)})
    early_rec = None
    if c["early_data"]:
        psk = os.urandom(h().digest_size)
        early_secret = derive_secret(h, hkdf_extract(h, b"", psk), b"c e traffic", ch)
        early_rec = layer13(suite, early_secret).encrypt(b"POST /transferir monto=100", 23)
        tr.add("C->S", "EarlyData(0-RTT)", early_rec, {"anti_replay": c["anti_replay"]}, True)
    t0 = time.perf_counter()
    sshare, server_shared = kex.server(cshare)
    tr.time("kex", t0)
    sh = hsmsg(2, u16(0x0303) + sr + v8(b"") + u16(sid) + u8(0) + v16(_ext(43, u16(0x0304)) + _ext(51, u16(kex.group) + v16(sshare))))
    tr.add("S->C", "ServerHello", sh, {"server_random": sr.hex(), "key_share_bytes": len(sshare)})
    th1 = ch + sh
    t0 = time.perf_counter()
    ks = keys13_hs(suite, server_shared, th1)
    tr.time("kdf", t0)
    s_hs_layer = layer13(suite, ks["s_hs"])
    ee = hsmsg(8, v16(b""))
    flight = [("EncryptedExtensions", ee)]
    if c["mtls"]:
        flight.append(("CertificateRequest", hsmsg(13, v8(b"") + v16(_ext(13, v16(u16(leaf_alg.scheme)))))))
    chain = [P["leaf"]["der"], P["inter"]["der"]]
    cert = hsmsg(11, v8(b"") + v24(b"".join(v24(d) + v16(b"") for d in chain)))
    flight.append(("Certificate", cert))
    transcript = th1 + b"".join(m for _, m in flight)
    t0 = time.perf_counter()
    cv_sig = leaf_alg.sign(P["leaf"]["sk"], b"\x20" * 64 + b"TLS 1.3, server CertificateVerify\x00" + h(transcript).digest())
    tr.time("sign", t0)
    cv = hsmsg(15, u16(leaf_alg.scheme) + v16(cv_sig))
    flight.append(("CertificateVerify", cv))
    transcript += cv
    sfin = hsmsg(20, finished13(suite, ks["s_hs"], transcript))
    flight.append(("Finished", sfin))
    transcript += sfin
    flight_recs = []
    for name, m in flight:
        rec = s_hs_layer.encrypt(m, 22)
        flight_recs.append(rec)
        f = {}
        if name == "Certificate":
            f = {"alg_hoja": c["sig"], "alg_ca": c["ca_sig"], "bytes_cadena": len(m)}
        if name == "CertificateVerify":
            f = {"firma": c["sig"], "bytes_firma": len(cv_sig)}
        tr.add("S->C", name, rec, f, True)
    t0 = time.perf_counter()
    client_shared = kex.finish(cst, sshare)
    tr.time("kex", t0)
    cks = keys13_hs(suite, client_shared, th1)
    checks = [{"paso": "secreto_compartido_igual", "ok": client_shared == server_shared}]
    dec_layer = layer13(suite, cks["s_hs"])
    plain_flight = [dec_layer.decrypt(rec) for rec in flight_recs]
    t0 = time.perf_counter()
    ok, steps, leaf_pk = verify_chain(chain, P["root"], leaf_alg, ca_alg)
    tr.time("verify_chain", t0)
    checks.append({"paso": "verificacion_cadena", "ok": ok, "detalle": steps})
    t_cv = th1 + b"".join(plain_flight[:-2])
    t0 = time.perf_counter()
    ok_cv = leaf_alg.verify(leaf_pk, b"\x20" * 64 + b"TLS 1.3, server CertificateVerify\x00" + h(t_cv).digest(), cv_sig) if leaf_pk is not None else False
    tr.time("verify_sig", t0)
    checks.append({"paso": "CertificateVerify_servidor", "ok": ok_cv})
    checks.append({"paso": "Finished_servidor", "ok": plain_flight[-1] == hsmsg(20, finished13(suite, cks["s_hs"], t_cv + plain_flight[-2]))})
    th2 = transcript
    c_hs_layer = layer13(suite, cks["c_hs"])
    ctrans = transcript
    if c["mtls"]:
        ccert = hsmsg(11, v8(b"") + v24(v24(P["client"]["der"]) + v16(b"") + v24(P["inter"]["der"]) + v16(b"")))
        ccv_sig = leaf_alg.sign(P["client"]["sk"], b"\x20" * 64 + b"TLS 1.3, client CertificateVerify\x00" + h(ctrans + ccert).digest())
        ccv = hsmsg(15, u16(leaf_alg.scheme) + v16(ccv_sig))
        tr.add("C->S", "Certificate(cliente)", c_hs_layer.encrypt(ccert, 22), {}, True)
        tr.add("C->S", "CertificateVerify(cliente)", c_hs_layer.encrypt(ccv, 22), {}, True)
        checks.append({"paso": "CertificateVerify_cliente", "ok": leaf_alg.verify(leaf_alg.load_pk(P["client"]["pkb"]), b"\x20" * 64 + b"TLS 1.3, client CertificateVerify\x00" + h(ctrans + ccert).digest(), ccv_sig)})
        ctrans += ccert + ccv
    cfin = hsmsg(20, finished13(suite, cks["c_hs"], ctrans))
    tr.add("C->S", "Finished", c_hs_layer.encrypt(cfin, 22), {}, True)
    checks.append({"paso": "Finished_cliente", "ok": cfin == hsmsg(20, finished13(suite, ks["c_hs"], ctrans))})
    t0 = time.perf_counter()
    cap = keys13_ap(suite, cks["master"], th2)
    sap = keys13_ap(suite, ks["master"], th2)
    tr.time("kdf", t0)
    cw = layer13(suite, cap["c_ap"])
    rec_app = cw.encrypt(APP_DATA, 23)
    tr.add("C->S", "ApplicationData", rec_app, {"bytes_plano": len(APP_DATA)}, True)
    checks.append({"paso": "datos_aplicacion", "ok": layer13(suite, sap["c_ap"]).decrypt(rec_app) == APP_DATA})
    capture = {"version": "1.3", "suite": suite, "kex": c["kex"], "cshare": cshare, "sshare": sshare, "th1": th1, "th2": th2, "records": [rec_app], "app_index": 0, "early_rec": early_rec, "cr": cr, "sr": sr}
    keylog = [
        f"CLIENT_HANDSHAKE_TRAFFIC_SECRET {cr.hex()} {cks['c_hs'].hex()}",
        f"SERVER_HANDSHAKE_TRAFFIC_SECRET {cr.hex()} {cks['s_hs'].hex()}",
        f"CLIENT_TRAFFIC_SECRET_0 {cr.hex()} {cap['c_ap'].hex()}",
        f"SERVER_TRAFFIC_SECRET_0 {cr.hex()} {cap['s_ap'].hex()}",
    ]
    return _result(c, tr, checks, capture, keylog, 0 if c["early_data"] else 1)


def _result(c, tr, checks, capture, keylog, rtt):
    c2s = sum(m["size"] for m in tr.msgs if m["dir"] == "C->S")
    s2c = sum(m["size"] for m in tr.msgs if m["dir"] == "S->C")
    ch = next(m["size"] for m in tr.msgs if m["name"] == "ClientHello")
    kex_pq = c["kex"] in KEX and KEX[c["kex"]].pq
    sig = SIGS[c["sig"]]
    return {
        "config": c,
        "messages": tr.msgs,
        "bytes": {"total": c2s + s2c, "c2s": c2s, "s2c": s2c, "client_hello": ch, "server_first_flight": s2c},
        "rtt": rtt,
        "timings_ms": tr.t,
        "ms_total": round(sum(v for k, v in tr.t.items() if k != "pki"), 3),
        "checks": checks,
        "handshake_ok": all(x["ok"] for x in checks),
        "properties": {
            "pfs": c["kex"] != "rsa",
            "pq_kex": kex_pq,
            "hybrid_kex": c["kex"] in KEX and hasattr(KEX[c["kex"]], "parts"),
            "pq_auth": not sig.quantum_forgeable() and not SIGS[c["ca_sig"]].quantum_forgeable(),
        },
        "keylog": keylog,
        "_capture": capture,
    }


def public(r):
    if isinstance(r, dict):
        return {k: public(v) for k, v in r.items() if not str(k).startswith("_")}
    if isinstance(r, list):
        return [public(x) for x in r]
    if isinstance(r, bytes):
        return r.hex()
    return r


def _decrypt_with(cap, shared):
    v, suite = cap["version"], cap["suite"]
    if v == "1.3":
        ks = keys13_hs(suite, shared, cap["th1"])
        ap = keys13_ap(suite, ks["master"], cap["th2"])
        return layer13(suite, ap["c_ap"]).decrypt(cap["records"][0])
    k = keys12(v, suite, shared, cap["cr"], cap["sr"])
    layer = layers12(v, suite, k)[0]
    out = None
    for i, rec in enumerate(cap["records"][: cap["app_index"] + 1]):
        out = layer.decrypt(rec)
    return out


def _r(name, success, evidence, mitigation):
    return {"attack": name, "success": bool(success), "evidence": evidence, "mitigation": mitigation}


def attack(cfg, kind, sim=None):
    c = normalize(cfg)
    r = sim or simulate(c)
    cap = r["_capture"]
    v, suite, kex = c["version"], c["suite"], c["kex"]
    st = SUITES[suite]
    if kind == "hndl":
        if kex == "rsa":
            sk = QVAULT.get(cap["server_pkb"])
            pms = sk.decrypt(cap["cke"], padding.PKCS1v15())
            pt = _decrypt_with(cap, pms)
            return _r(kind, pt == APP_DATA, {"oraculo": "Shor factoriza RSA del certificado", "texto_recuperado": pt.decode(errors="replace")}, "kex hibrido x25519mlkem768 en TLS 1.3")
        k = KEX[kex]
        shared = k.quantum_break(cap["cshare"], cap["sshare"])
        if shared is None:
            ev = {"oraculo": "Shor sobre componentes clasicos", "componentes_rotos": k.partial_break(cap["cshare"], cap["sshare"]) if hasattr(k, "partial_break") else [], "resultado": "ML-KEM resiste; secreto incompleto"}
            return _r(kind, False, ev, "mantener")
        pt = _decrypt_with(cap, shared)
        return _r(kind, pt == APP_DATA, {"oraculo": f"Shor resuelve logaritmo discreto {kex}", "texto_recuperado": pt.decode(errors="replace")}, "migrar a x25519mlkem768 / mlkem1024")
    if kind == "key_compromise":
        if kex == "rsa":
            pms = pki(c["sig"], c["ca_sig"])["leaf"]["sk"].decrypt(cap["cke"], padding.PKCS1v15())
            pt = _decrypt_with(cap, pms)
            return _r(kind, pt == APP_DATA, {"clave_robada": "privada RSA del servidor", "texto_recuperado": pt.decode(errors="replace")}, "ECDHE/ML-KEM efimero (PFS)")
        return _r(kind, False, {"motivo": "claves efimeras, la clave del certificado no deriva el secreto"}, "mantener")
    if kind == "downgrade":
        server_versions = VERSIONS[VERSIONS.index(c["server_min_version"]):VERSIONS.index(v) + 1]
        client_versions = VERSIONS[VERSIONS.index(c["client_min_version"]):VERSIONS.index(v) + 1]
        common = [x for x in server_versions if x in client_versions]
        lowest = common[0] if common else v
        if lowest == v:
            return _r(kind, False, {"motivo": "no existe version inferior comun", "versiones_comunes": common}, "mantener")
        if v == "1.3":
            fake_sr = os.urandom(24) + DOWNGRADE_SENTINEL
            return _r(kind, False, {"forzado_a": lowest, "server_random_fin": fake_sr[-8:].hex(), "deteccion": "centinela DOWNGRD en ServerHello.random (RFC 8446 4.1.3)"}, "mantener; aun asi subir server_min_version a 1.2")
        if c["fallback_scsv"]:
            return _r(kind, False, {"forzado_a": lowest, "deteccion": "TLS_FALLBACK_SCSV 0x5600 -> alerta inappropriate_fallback"}, "subir server_min_version")
        return _r(kind, True, {"forzado_a": lowest, "versiones_comunes": common}, "server_min_version=1.2, fallback_scsv=true, preferir 1.3")
    if kind == "beast":
        if v == "1.0" and st["type"] == "cbc":
            tr = cap["cbc_trace"]
            pred = len(tr) > 1 and tr[1]["iv"] == tr[0]["last_block"]
            return _r(kind, pred, {"iv_registro_n": tr[1]["iv"] if len(tr) > 1 else None, "ultimo_bloque_n-1": tr[0]["last_block"], "iv_predecible": pred}, "TLS>=1.1 o AEAD")
        return _r(kind, False, {"motivo": "IV explicito/AEAD"}, "mantener")
    if kind == "sweet32":
        return _r(kind, st.get("block") == 8, {"bloque_bits": st.get("block", 0) * 8, "limite_cumpleanos": "2^32 bloques ~ 32 GB" if st.get("block") == 8 else None}, "AES-GCM / ChaCha20")
    if kind == "rc4_bias":
        return _r(kind, st["type"] == "stream", {"suite": suite}, "eliminar RC4 (RFC 7465)")
    if kind == "bleichenbacher":
        if kex != "rsa":
            return _r(kind, False, {"motivo": "sin transporte RSA"}, "mantener")
        sk = pki(c["sig"], c["ca_sig"])["leaf"]["sk"]

        pn = sk.private_numbers()
        n, d, kl = pn.public_numbers.n, pn.d, (pn.public_numbers.n.bit_length() + 7) // 8

        def oracle(ct):
            m = pow(int.from_bytes(ct, "big") % n, d, n).to_bytes(kl, "big")
            valid = m[:2] == b"\x00\x02" and b"\x00" in m[10:]
            return "decrypt_ok" if valid or c["constant_time_rsa"] else "bad_padding_alert"

        bogus = os.urandom(len(cap["cke"]))
        resp = {oracle(cap["cke"]), oracle(bogus)}
        return _r(kind, len(resp) > 1, {"respuestas_distintas": sorted(resp), "consultas_estimadas": "1e4-1e6"}, "eliminar kex RSA; tratamiento constante RFC 5246 7.4.7.1")
    if kind == "replay_0rtt":
        if not c["early_data"]:
            return _r(kind, False, {"motivo": "0-RTT deshabilitado"}, "mantener")
        seen, accepted = set(), 0
        for _ in range(2):
            if c["anti_replay"] and cap["early_rec"] in seen:
                continue
            seen.add(cap["early_rec"])
            accepted += 1
        return _r(kind, accepted > 1, {"aceptados": accepted, "registro": cap["early_rec"][:16].hex()}, "anti_replay=true o early_data solo idempotente")
    if kind == "cert_tamper":
        P = pki(c["sig"], c["ca_sig"])
        tampered = bytearray(P["leaf"]["der"])
        tampered[40] ^= 0xFF
        ok, steps, _ = verify_chain([bytes(tampered), P["inter"]["der"]], P["root"], SIGS[c["sig"]], SIGS[c["ca_sig"]])
        success = (not ok) and not c["verify_cert"]
        return _r(kind, success, {"cadena_valida": ok, "verify_cert": c["verify_cert"], "pasos": steps}, "verify_cert=true")
    if kind == "quantum_impersonation":
        forg = SIGS[c["sig"]].quantum_forgeable() or SIGS[c["ca_sig"]].quantum_forgeable()
        return _r(kind, forg, {"hoja": c["sig"], "ca": c["ca_sig"], "nota": "ataque activo post-CRQC, no retroactivo"}, "ML-DSA o composite ecdsa_p256_mldsa65 en hoja y CA")
    if kind == "amplification":
        b = r["bytes"]
        limit = 3 * max(b["client_hello"], 1200)
        return _r(kind, b["server_first_flight"] > limit, {"primer_vuelo_servidor": b["server_first_flight"], "limite_quic_3x": limit}, "compresion de certificados RFC 8879, cadenas cortas, KEMTLS/abridged")
    if kind == "middlebox_fragmentation":
        chs = r["bytes"]["client_hello"]
        risk = chs > 1460 or 256 <= chs <= 511
        return _r(kind, risk, {"client_hello_bytes": chs, "supera_mss": chs > 1460, "rango_bug_256_511": 256 <= chs <= 511}, "probar middleboxes; padding extension; HRR")
    raise ValueError(f"ataque desconocido {kind}")


def attack_all(cfg):
    c = normalize(cfg)
    r = simulate(c)
    return [attack(c, k, r) for k in SCORE_WEIGHTS["attacks"]]


def score(cfg, weights=None):
    w = weights or SCORE_WEIGHTS
    c = normalize(cfg)
    r = simulate(c)
    atks = [attack(c, k, r) for k in w["attacks"]]
    vulns = [a["attack"] for a in atks if a["success"]]
    sec = max(0, 100 - sum(w["attacks"][a] for a in vulns))
    if not r["handshake_ok"]:
        sec = 0
    perf = max(0.0, 100 - r["bytes"]["total"] / 400 - r["rtt"] * 10 - r["ms_total"] / 50)
    comp = (w["compat_kex"].get(c["kex"], 50) + w["compat_sig"].get(c["sig"], 50) + w["compat_sig"].get(c["ca_sig"], 50) + w["compat_version"][c["version"]]) / 4
    t = w["total"]
    total = t["security"] * sec + t["performance"] * perf + t["compatibility"] * comp
    return {
        "config": c, "total": round(total, 2), "security": sec, "performance": round(perf, 2), "compatibility": round(comp, 2),
        "vulnerabilities": vulns, "bytes": r["bytes"], "rtt": r["rtt"], "ms_total": r["ms_total"], "properties": r["properties"], "handshake_ok": r["handshake_ok"],
    }


def cached_score(cfg):
    c = normalize(cfg)
    k = tuple(sorted((a, str(b)) for a, b in c.items()))
    if k not in _SCORE_CACHE:
        if len(_SCORE_CACHE) > 200:
            _SCORE_CACHE.clear()
        _SCORE_CACHE[k] = score(c)
    return _SCORE_CACHE[k]


def diff(old, new):
    a, b = cached_score(old), cached_score(new)
    va, vb = set(a["vulnerabilities"]), set(b["vulnerabilities"])
    props = {k: [a["properties"][k], b["properties"][k]] for k in a["properties"] if a["properties"][k] != b["properties"][k]}
    return {
        "total": [a["total"], b["total"]], "security": [a["security"], b["security"]], "performance": [a["performance"], b["performance"]],
        "compatibility": [a["compatibility"], b["compatibility"]], "bytes": [a["bytes"]["total"], b["bytes"]["total"]], "rtt": [a["rtt"], b["rtt"]],
        "vulnerabilidades": [a["vulnerabilities"], b["vulnerabilities"]], "nuevas_vulnerabilidades": sorted(vb - va), "vulnerabilidades_eliminadas": sorted(va - vb), "propiedades": props,
    }


def compare(cfgs):
    out = []
    for cfg in cfgs:
        try:
            out.append(score(cfg))
        except ValueError as e:
            out.append({"config": cfg, "error": str(e)})
    return sorted(out, key=lambda x: -x.get("total", -1))


def mutate(cfg, changes):
    c = copy.deepcopy(cfg or {})
    c.update(changes or {})
    return score(c)


PRESETS = {
    "legacy_tls10": {"version": "1.0", "kex": "rsa", "sig": "rsa_pkcs1_2048", "suite": "aes_128_cbc_sha", "server_min_version": "1.0", "client_min_version": "1.0", "fallback_scsv": False, "constant_time_rsa": False},
    "tls11_3des": {"version": "1.1", "kex": "secp256r1", "sig": "rsa_pkcs1_2048", "suite": "3des_ede_cbc_sha", "server_min_version": "1.0", "client_min_version": "1.0"},
    "tls12_ecdhe": {"version": "1.2", "kex": "x25519", "sig": "ecdsa_p256", "suite": "aes_128_gcm"},
    "tls13_classic": {"version": "1.3", "kex": "x25519", "sig": "ecdsa_p256", "suite": "aes_128_gcm"},
    "tls13_hybrid": {"version": "1.3", "kex": "x25519mlkem768", "sig": "ecdsa_p256", "suite": "aes_128_gcm"},
    "tls13_hybrid_composite": {"version": "1.3", "kex": "x25519mlkem768", "sig": "ecdsa_p256_mldsa65", "suite": "aes_256_gcm"},
    "tls13_pqc_pure": {"version": "1.3", "kex": "mlkem1024", "sig": "mldsa87", "suite": "aes_256_gcm"},
}
