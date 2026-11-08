import json
import mimetypes
import threading
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import uuid

from . import decoy, lab, tutor, webapi
from .llm import ClaudeCLI, engine_status
from .agents import ROLES
from .pipeline import DEFAULT_GOAL, Pipeline, invariants, report
from .toolbox import Toolbox

UI = Path(__file__).resolve().parent / "ui"


class Jobs:
    def __init__(self):
        self.lock = threading.Lock()
        self.state = {"running": False, "kind": None, "log": [], "result": None, "error": None}

    def log(self, *a):
        with self.lock:
            self.state["log"] = (self.state["log"] + [" ".join(str(x) for x in a)])[-300:]

    def start(self, kind, fn):
        with self.lock:
            if self.state["running"]:
                return {"error": "ya hay un trabajo en curso"}
            self.state.update({"running": True, "kind": kind, "log": [], "result": None, "error": None})

        def run():
            try:
                r = fn()
                with self.lock:
                    self.state["result"] = lab.public(r)
            except BaseException as e:
                with self.lock:
                    self.state["error"] = f"{type(e).__name__}: {e}"
                    self.state["log"].append(traceback.format_exc()[-1500:])
            finally:
                with self.lock:
                    self.state["running"] = False

        threading.Thread(target=run, daemon=True).start()
        return {"ok": True}


def make_handler(store):
    tb = Toolbox(store)
    jobs = Jobs()

    db = store.db.execute("pragma database_list").fetchone()[2]
    chats = {}
    engine = {}

    def pipeline(goal):
        p = Pipeline(store, ClaudeCLI(db), goal or DEFAULT_GOAL, verbose=True)
        p.say = lambda *a: jobs.log(*a)
        return p

    def ask(b):
        cid = b.get("chat") or uuid.uuid4().hex
        ch = chats.setdefault(cid, {"events": [], "running": False, "session": None})
        if ch["running"]:
            return {"error": "el tutor sigue respondiendo"}
        ch["running"] = True
        ch["events"].append({"kind": "user", "data": b["question"]})

        def run():
            try:
                r = tutor.ask(b["question"], b.get("context"), ch["session"], lambda k, d: ch["events"].append({"kind": k, "data": d}), ClaudeCLI(db))
                ch["session"] = r["session"] or ch["session"]
                ch["events"].append({"kind": "answer", "data": r["answer"]})
                if r["error"]:
                    ch["events"].append({"kind": "error", "data": r["error"]})
            except BaseException as e:
                ch["events"].append({"kind": "error", "data": f"{type(e).__name__}: {e}"})
            finally:
                ch["running"] = False

        threading.Thread(target=run, daemon=True).start()
        return {"chat": cid}

    def poll(q):
        ch = chats.get(q["chat"][0])
        if not ch:
            return {"error": "chat no existe"}
        since = int(q.get("since", ["0"])[0])
        return {"events": ch["events"][since:], "next": len(ch["events"]), "running": ch["running"]}

    def eng(q):
        if not engine or q.get("refresh"):
            engine.update(engine_status())
        return engine

    GET = {
        "/api/catalog": lambda q: webapi.dispatch("/api/catalog"),
        "/api/presets": lambda q: webapi.dispatch("/api/presets"),
        "/api/report": lambda q: report(store),
        "/api/invariants": lambda q: invariants(),
        "/api/hits": lambda q: decoy.hits(int(q.get("limit", ["100"])[0])),
        "/api/decoys": lambda q: decoy.active(),
        "/api/patches": lambda q: store.patches(),
        "/api/patch": lambda q: store.patch(int(q["id"][0])),
        "/api/events": lambda q: store.events(int(q.get("limit", ["40"])[0]), q.get("agent", [None])[0]),
        "/api/playbook": lambda q: {"actual": store.playbook(q["agent"][0]), "historial": store.playbook_history(q["agent"][0])},
        "/api/agents": lambda q: {n: {"mission": r["mission"], "rewards": [x["reward"] for x in reversed(store.rewards(n, 20))], "playbook": store.playbook(n)} for n, r in ROLES.items()},
        "/api/job": lambda q: jobs.state,
        "/api/engine": eng,
        "/api/ask/poll": poll,
    }
    POST = {
        "/api/simulate": lambda b: webapi.dispatch("/api/simulate", b),
        "/api/score": lambda b: webapi.dispatch("/api/score", b),
        "/api/attack_all": lambda b: webapi.dispatch("/api/attack_all", b),
        "/api/compare": lambda b: webapi.dispatch("/api/compare", {"configs": b.get("configs") or list(lab.PRESETS.values()) + [r["config"] for r in store.best_configs(5)]}),
        "/api/ask": ask,
        "/api/decoy/start": lambda b: decoy.deploy(int(b["port"]), b.get("profile", "alert"), b.get("host", "127.0.0.1")),
        "/api/decoy/stop": lambda b: decoy.stop(int(b["port"])),
        "/api/decoy/probe": lambda b: decoy.probe(int(b["port"]), b.get("tls", "1.0"), b.get("host", "127.0.0.1")),
        "/api/validate": lambda b: tb.validate_patch(int(b["id"])),
        "/api/approve": lambda b: tb.approve_patch(int(b["id"])),
        "/api/run": lambda b: jobs.start("ciclos", lambda: pipeline(b.get("goal")).run(int(b.get("cycles", 1)))),
        "/api/agent": lambda b: jobs.start(f"agente {b['name']}", lambda: pipeline(b.get("goal")).run_agent(b["name"])),
    }

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype="application/json; charset=utf-8"):
            data = body if isinstance(body, bytes) else json.dumps(body, default=str, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            u = urlparse(self.path)
            if u.path not in GET and u.path in webapi.ROUTES:
                return self._send(200, webapi.dispatch(u.path, {}))
            if u.path in GET:
                try:
                    return self._send(200, GET[u.path](parse_qs(u.query)))
                except Exception as e:
                    return self._send(400, {"error": f"{type(e).__name__}: {e}"})
            rel = "index.html" if u.path in ("/", "") else u.path.lstrip("/")
            f = (UI / rel).resolve()
            if UI not in f.parents or not f.is_file():
                return self._send(404, {"error": "no encontrado"})
            self._send(200, f.read_bytes(), (mimetypes.guess_type(str(f))[0] or "application/octet-stream") + ("; charset=utf-8" if f.suffix in (".html", ".js", ".css") else ""))

        def do_POST(self):
            u = urlparse(self.path)
            if u.path not in POST and u.path not in webapi.ROUTES:
                return self._send(404, {"error": "no encontrado"})
            if self.headers.get("Origin") and not self.headers["Origin"].startswith(("http://127.0.0.1", "http://localhost")):
                return self._send(403, {"error": "origen no permitido"})
            try:
                n = int(self.headers.get("Content-Length", 0))
                body = json.loads(self.rfile.read(n) or b"{}")
                self._send(200, POST[u.path](body) if u.path in POST else webapi.dispatch(u.path, body))
            except SystemExit as e:
                self._send(400, {"error": str(e)})
            except Exception as e:
                self._send(400, {"error": f"{type(e).__name__}: {e}"})

    return H


def serve(port, store, open_browser=True):
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(store))
    url = f"http://127.0.0.1:{port}"
    print(f"PQCLab UI en {url}  (Ctrl+C para salir)", flush=True)
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
