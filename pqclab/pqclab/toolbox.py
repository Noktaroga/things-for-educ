import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from . import decoy, lab
from .primitives import KEX, SIGS, SUITES

ROOT = Path(__file__).resolve().parent.parent
EXCLUDE = {"pqclab_data", "__pycache__", ".git", ".pytest_cache", ".pytest_tmp"}

CONFIG_SCHEMA = {
    "type": "object",
    "properties": {
        "version": {"type": "string", "enum": lab.VERSIONS},
        "kex": {"type": "string", "enum": ["rsa"] + list(KEX)},
        "sig": {"type": "string", "enum": list(SIGS)},
        "ca_sig": {"type": "string", "enum": list(SIGS)},
        "suite": {"type": "string", "enum": list(SUITES)},
        "mtls": {"type": "boolean"},
        "early_data": {"type": "boolean"},
        "anti_replay": {"type": "boolean"},
        "server_min_version": {"type": "string", "enum": lab.VERSIONS},
        "client_min_version": {"type": "string", "enum": lab.VERSIONS},
        "fallback_scsv": {"type": "boolean"},
        "verify_cert": {"type": "boolean"},
        "constant_time_rsa": {"type": "boolean"},
    },
}


def _safe(path):
    p = (ROOT / path).resolve()
    if ROOT not in p.parents and p != ROOT:
        raise ValueError("ruta fuera del proyecto")
    return p


def _clip(obj, n=12000):
    s = json.dumps(obj, default=str, ensure_ascii=False)
    return s if len(s) <= n else s[:n] + "...[truncado]"


class Toolbox:
    def __init__(self, store):
        self.store = store
        self.specs = {}
        self.handlers = {}
        self._register()

    def tool(self, name, desc, props, required, fn):
        self.specs[name] = {"name": name, "description": desc, "input_schema": {"type": "object", "properties": props, "required": required}}
        self.handlers[name] = fn

    def subset(self, names):
        return [self.specs[n] for n in names]

    def call(self, name, args):
        try:
            return _clip(self.handlers[name](**(args or {})))
        except Exception as e:
            return _clip({"error": f"{type(e).__name__}: {e}"})

    def _register(self):
        S = CONFIG_SCHEMA
        self.tool("list_algorithms", "Catalogo de versiones, kex, firmas, suites, flags, ataques y reglas de validez.", {}, [], lambda: lab.catalog())
        self.tool("presets", "Configuraciones de referencia pre y post PQC.", {}, [], lambda: lab.PRESETS)
        self.tool("simulate", "Ejecuta handshake TLS completo con criptografia real y devuelve mensajes, bytes, RTT, tiempos, verificaciones y keylog.", {"config": S}, ["config"], lambda config: lab.public(lab.simulate(config)))
        self.tool("score", "Puntaje determinista: seguridad (ataques), rendimiento, compatibilidad, total.", {"config": S}, ["config"], lambda config: lab.score(config))
        self.tool("attack", "Ejecuta un ataque concreto contra una configuracion.", {"config": S, "kind": {"type": "string", "enum": list(lab.SCORE_WEIGHTS["attacks"])}}, ["config", "kind"], lambda config, kind: lab.public(lab.attack(config, kind)))
        self.tool("attack_all", "Ejecuta todos los ataques conocidos.", {"config": S}, ["config"], lambda config: lab.public(lab.attack_all(config)))
        self.tool("compare", "Compara y ordena varias configuraciones por puntaje.", {"configs": {"type": "array", "items": S}}, ["configs"], lambda configs: lab.compare(configs))
        self.tool("mutate", "Aplica cambios a una configuracion y devuelve su puntaje.", {"config": S, "changes": S}, ["config", "changes"], lambda config, changes: lab.mutate(config, changes))
        self.tool("score_weights", "Pesos actuales del juez determinista.", {}, [], lambda: lab.SCORE_WEIGHTS)
        self.tool("best_configs", "Mejores configuraciones historicas.", {"k": {"type": "integer"}}, [], lambda k=5: [{"id": r["id"], "total": r["total"], "config": r["config"], "vulns": r["result"].get("vulnerabilities")} for r in self.store.best_configs(k)])
        self.tool("search_findings", "Busca hallazgos de investigacion guardados.", {"query": {"type": "string"}, "k": {"type": "integer"}}, [], lambda query=None, k=10: self.store.findings(k, query))
        self.tool("recent_experiments", "Experimentos recientes del laboratorista.", {"k": {"type": "integer"}}, [], lambda k=5: self.store.experiments(k))
        self.tool("list_files", "Lista archivos del proyecto.", {"subdir": {"type": "string"}}, [], self._list_files)
        self.tool("read_file", "Lee un archivo del proyecto.", {"path": {"type": "string"}, "start": {"type": "integer"}, "end": {"type": "integer"}}, ["path"], self._read_file)
        self.tool("run_tests", "Ejecuta pytest sobre el proyecto actual.", {}, [], lambda: self._pytest(ROOT))
        self.tool("list_patches", "Lista parches en staging.", {"status": {"type": "string"}}, [], lambda status=None: self.store.patches(status))
        self.tool("validate_patch", "Aplica un parche en copia temporal y ejecuta tests.", {"patch_id": {"type": "integer"}}, ["patch_id"], self.validate_patch)
        self.tool("deploy_decoy", "Levanta un endpoint señuelo TLS local que registra ClientHello (JA3/JA4, ofertas legacy/PQ).", {"port": {"type": "integer"}, "profile": {"type": "string", "enum": list(decoy.PROFILES)}}, ["port"], lambda port, profile="alert": decoy.deploy(port, profile))
        self.tool("decoy_hits", "Conexiones capturadas por señuelos.", {"limit": {"type": "integer"}}, [], lambda limit=50: decoy.hits(limit))
        self.tool("decoy_active", "Señuelos activos.", {}, [], decoy.active)
        self.tool("parse_client_hello", "Analiza un ClientHello en hex (JA3/JA4, versiones, grupos PQ).", {"hex": {"type": "string"}}, ["hex"], lambda hex: decoy.parse_client_hello(bytes.fromhex(hex)))

    def _list_files(self, subdir=""):
        base = _safe(subdir or ".")
        return sorted(str(p.relative_to(ROOT)) for p in base.rglob("*") if p.is_file() and not EXCLUDE & set(p.relative_to(ROOT).parts))

    def _read_file(self, path, start=1, end=400):
        lines = _safe(path).read_text().splitlines()
        return "\n".join(f"{i}\t{l}" for i, l in enumerate(lines[start - 1:end], start))

    @staticmethod
    def _pytest(cwd):
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", "tests"], cwd=cwd, capture_output=True, text=True, timeout=900, env={**os.environ, "PQCLAB_NESTED": "1"})
        return {"ok": r.returncode == 0, "output": (r.stdout + r.stderr)[-4000:]}

    def _apply(self, diff, cwd, check=False):
        args = ["git", "apply", "--whitespace=nowarn"] + (["--check"] if check else []) + ["-"]
        r = subprocess.run(args, cwd=cwd, input=diff, capture_output=True, text=True)
        return r.returncode == 0, r.stderr

    def validate_patch(self, patch_id):
        p = self.store.patch(patch_id)
        if not p:
            return {"error": "no existe"}
        for line in p["diff"].splitlines():
            if line.startswith(("+++ ", "--- ")) and (".." in line or line[4:].startswith("/") and line[4:] != "/dev/null"):
                self.store.update_patch(patch_id, "rejected", "ruta insegura")
                return {"ok": False, "error": "ruta insegura"}
        tmp = Path(tempfile.mkdtemp(prefix="pqclab_patch_"))
        try:
            shutil.copytree(ROOT, tmp / "w", ignore=shutil.ignore_patterns(*EXCLUDE))
            ok, err = self._apply(p["diff"], tmp / "w")
            if not ok:
                self.store.update_patch(patch_id, "failed_apply", err)
                return {"ok": False, "stage": "apply", "error": err}
            t = self._pytest(tmp / "w")
            self.store.update_patch(patch_id, "validated" if t["ok"] else "failed_tests", t["output"])
            return {"ok": t["ok"], "stage": "tests", "output": t["output"]}
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def approve_patch(self, patch_id):
        p = self.store.patch(patch_id)
        if not p or p["status"] != "validated":
            return {"ok": False, "error": "solo parches validados"}
        ok, err = self._apply(p["diff"], ROOT)
        self.store.update_patch(patch_id, "applied" if ok else "failed_apply", err)
        return {"ok": ok, "error": err}
