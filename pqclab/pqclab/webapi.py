import json

from . import knowledge, lab


def _safe_score(cfg):
    try:
        return lab.score(cfg)
    except ValueError as e:
        return {"config": cfg, "error": str(e)}


def _attack_all(cfg):
    s = _safe_score(cfg)
    if "error" in s:
        return {"score": s, "attacks": []}
    return {"score": s, "attacks": lab.public(lab.attack_all(cfg))}


def _state(c):
    return {"config": c, "options": lab.options(c), "irrelevant": lab.irrelevant(c), "violations": lab.violations(c)}


def _change(b):
    c, cambios = lab.adjust(b["config"], b["field"])
    st = _state(c)
    st.update({"cambios": cambios, "ficha": knowledge.ficha(b["field"], c[b["field"]]), "fichas_ajustes": [knowledge.ficha(x["campo"], x["despues"]) for x in cambios]})
    return st


ROUTES = {
    "/api/knowledge": lambda b: knowledge.all_knowledge(),
    "/api/options": lambda b: _state(lab._base(b.get("config"))),
    "/api/change": _change,
    "/api/diff": lambda b: lab.diff(b["old"], b["new"]),
    "/api/catalog": lambda b: lab.catalog(),
    "/api/presets": lambda b: lab.PRESETS,
    "/api/simulate": lambda b: lab.public(lab.simulate(b["config"])),
    "/api/score": lambda b: _safe_score(b["config"]),
    "/api/attack_all": lambda b: _attack_all(b["config"]),
    "/api/compare": lambda b: lab.compare(b.get("configs") or list(lab.PRESETS.values())),
}


def dispatch(path, body=None):
    if path not in ROUTES:
        return {"error": f"ruta no disponible: {path}"}
    try:
        return ROUTES[path](body or {})
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}


def dispatch_json(path, body_json="{}"):
    return json.dumps(dispatch(path, json.loads(body_json or "{}")), default=str, ensure_ascii=False)
