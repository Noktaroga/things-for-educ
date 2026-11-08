import hashlib
import json
import socket
import struct
import threading
import time
from pathlib import Path

GREASE = {0x0A0A + 0x1010 * i for i in range(16)}
WEAK_SUITES = {0x0003, 0x0004, 0x0005, 0x0006, 0x0008, 0x0009, 0x000A, 0x0011, 0x0014, 0x0017, 0x0018, 0x0019, 0x002F, 0x0035, 0xC007, 0xC011, 0xC012, 0xC008}
PQ_GROUPS = {0x11EC: "X25519MLKEM768", 0x11EB: "SecP256r1MLKEM768", 0x11ED: "SecP384r1MLKEM1024", 0x0200: "MLKEM512", 0x0201: "MLKEM768", 0x0202: "MLKEM1024", 0x6399: "X25519Kyber768Draft00"}
PROFILES = ("alert", "tarpit", "legacy_bait", "silent")

_RUNNING = {}


def parse_client_hello(data):
    if len(data) < 9 or data[0] != 0x16 or data[5] != 0x01:
        return {"tls": False, "first_bytes": data[:32].hex()}
    p = 9
    legacy = struct.unpack(">H", data[p:p + 2])[0]
    p += 34
    p += 1 + data[p]
    n = struct.unpack(">H", data[p:p + 2])[0]
    suites = [struct.unpack(">H", data[p + 2 + i:p + 4 + i])[0] for i in range(0, n, 2)]
    p += 2 + n
    p += 1 + data[p]
    exts, groups, pf, versions, sigalgs, sni, alpn = [], [], [], [], [], None, []
    if p + 2 <= len(data):
        end = p + 2 + struct.unpack(">H", data[p:p + 2])[0]
        p += 2
        while p + 4 <= min(end, len(data)):
            t, ln = struct.unpack(">HH", data[p:p + 4])
            body = data[p + 4:p + 4 + ln]
            exts.append(t)
            if t == 10:
                groups = [struct.unpack(">H", body[2 + i:4 + i])[0] for i in range(0, len(body) - 2, 2)]
            elif t == 11:
                pf = list(body[1:])
            elif t == 43:
                versions = [struct.unpack(">H", body[1 + i:3 + i])[0] for i in range(0, len(body) - 1, 2)]
            elif t == 13:
                sigalgs = [struct.unpack(">H", body[2 + i:4 + i])[0] for i in range(0, len(body) - 2, 2)]
            elif t == 0 and len(body) > 5:
                sni = body[5:].decode(errors="replace")
            elif t == 16 and len(body) > 2:
                q = 2
                while q < len(body):
                    alpn.append(body[q + 1:q + 1 + body[q]].decode(errors="replace"))
                    q += 1 + body[q]
            p += 4 + ln
    ng = lambda xs: [x for x in xs if x not in GREASE]
    ja3s = f"{legacy},{'-'.join(map(str, ng(suites)))},{'-'.join(map(str, ng(exts)))},{'-'.join(map(str, ng(groups)))},{'-'.join(map(str, pf))}"
    maxv = max(ng(versions) or [legacy])
    ja4 = f"t{ {0x0304: '13', 0x0303: '12', 0x0302: '11', 0x0301: '10'}.get(maxv, '00') }{'d' if sni else 'i'}{len(ng(suites)):02d}{len(ng(exts)):02d}{(alpn[0][:1] + alpn[0][-1:]) if alpn else '00'}_{hashlib.sha256(','.join(f'{x:04x}' for x in sorted(ng(suites))).encode()).hexdigest()[:12]}_{hashlib.sha256((','.join(f'{x:04x}' for x in sorted(e for e in ng(exts) if e not in (0, 16))) + '_' + ','.join(f'{x:04x}' for x in sigalgs)).encode()).hexdigest()[:12]}"
    return {
        "tls": True,
        "legacy_version": hex(legacy),
        "max_version": hex(maxv),
        "sni": sni,
        "alpn": alpn,
        "suites": [hex(x) for x in ng(suites)],
        "groups": [PQ_GROUPS.get(g, hex(g)) for g in ng(groups)],
        "ja3": hashlib.md5(ja3s.encode()).hexdigest(),
        "ja3_string": ja3s,
        "ja4": ja4.replace(" ", ""),
        "offers_legacy": maxv < 0x0303 or bool(WEAK_SUITES & set(suites)),
        "offers_pq": bool(PQ_GROUPS.keys() & set(groups)),
        "weak_suites": [hex(x) for x in WEAK_SUITES & set(suites)],
    }


def _respond(conn, profile):
    if profile == "alert" or profile == "legacy_bait":
        conn.sendall(b"\x15\x03\x01\x00\x02\x02\x28")
    elif profile == "tarpit":
        conn.sendall(b"\x16\x03\x03")
        for _ in range(30):
            time.sleep(1)
            conn.sendall(b"\x00")


def _serve(port, host, profile, log, stop):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((host, port))
    s.listen(16)
    s.settimeout(0.5)
    while not stop.is_set():
        try:
            conn, addr = s.accept()
        except socket.timeout:
            continue
        threading.Thread(target=_handle, args=(conn, addr, port, profile, log), daemon=True).start()
    s.close()


def _handle(conn, addr, port, profile, log):
    try:
        conn.settimeout(5)
        data = b""
        while len(data) < 5 or (data[0] == 0x16 and len(data) < 5 + struct.unpack(">H", data[3:5])[0]):
            chunk = conn.recv(16384)
            if not chunk:
                break
            data += chunk
        info = parse_client_hello(data)
        info.update({"ts": time.time(), "src": f"{addr[0]}:{addr[1]}", "port": port, "profile": profile})
        with open(log, "a") as f:
            f.write(json.dumps(info) + "\n")
        _respond(conn, profile)
    except OSError:
        pass
    finally:
        conn.close()


def deploy(port, profile="alert", host="127.0.0.1", log="pqclab_data/decoy_hits.jsonl"):
    if profile not in PROFILES:
        raise ValueError(f"perfil invalido, usar {PROFILES}")
    if port in _RUNNING:
        return {"port": port, "status": "ya_activo"}
    Path(log).parent.mkdir(parents=True, exist_ok=True)
    stop = threading.Event()
    t = threading.Thread(target=_serve, args=(port, host, profile, log, stop), daemon=True)
    t.start()
    _RUNNING[port] = {"stop": stop, "profile": profile, "host": host}
    time.sleep(0.2)
    return {"port": port, "host": host, "profile": profile, "status": "activo", "probar": f"openssl s_client -connect {host}:{port} -tls1"}


def stop(port):
    r = _RUNNING.pop(port, None)
    if r:
        r["stop"].set()
    return {"port": port, "status": "detenido" if r else "no_existe"}


def active():
    return [{"port": p, "profile": v["profile"], "host": v["host"]} for p, v in _RUNNING.items()]


def hits(limit=50, log="pqclab_data/decoy_hits.jsonl"):
    p = Path(log)
    if not p.exists():
        return []
    lines = p.read_text().splitlines()[-limit:]
    return [json.loads(x) for x in lines]


def probe(port, tls="1.0", host="127.0.0.1"):
    import ssl
    import warnings
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        tv = {"1.0": ssl.TLSVersion.TLSv1, "1.1": ssl.TLSVersion.TLSv1_1, "1.2": ssl.TLSVersion.TLSv1_2, "1.3": ssl.TLSVersion.TLSv1_3}[tls]
        try:
            ctx.minimum_version = tv
            ctx.maximum_version = tv
            if tls in ("1.0", "1.1"):
                ctx.set_ciphers("ALL:@SECLEVEL=0")
        except (ValueError, ssl.SSLError):
            pass
    try:
        with socket.create_connection((host, port), timeout=5) as s, ctx.wrap_socket(s, server_hostname="banco.lab") as t:
            return {"probe": tls, "conectado": t.version()}
    except (OSError, ssl.SSLError) as e:
        return {"probe": tls, "respuesta": str(e)}
