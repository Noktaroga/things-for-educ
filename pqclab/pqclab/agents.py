import json

BASE = (
    "Operas dentro de PQCLab, un laboratorio local que ejecuta handshakes TLS 1.0-1.3 pre y post cuanticos con criptografia real "
    "(X25519, P-256, RSA, ML-KEM FIPS 203, ML-DSA FIPS 204, AES-GCM, ChaCha20, CBC, RC4) y ataques reproducibles. "
    "Reglas: no inventes primitivas criptograficas; solo combina, configura, ataca y mide algoritmos estandarizados o en borrador IETF/NIST. "
    "Toda afirmacion de mejora debe estar respaldada por una llamada a herramienta. Responde en espanol tecnico. Termina siempre llamando a submit."
)

CFG_ITEM = {"type": "object"}

ROLES = {
    "investigador": {
        "mission": "Investigar en la web novedades relevantes: borradores IETF (hybrid kex, ML-DSA en TLS, composite, KEMTLS, compresion de certificados), FIPS/NIST, CNSA 2.0, versiones de OpenSSL/BoringSSL/rustls/liboqs, CVEs TLS/PQC (KyberSlash, side channels), soporte en navegadores y CDNs, tamanos y rendimiento medidos. Cada hallazgo con fuentes primarias y su impacto concreto en el laboratorio.",
        "tools": ["search_findings", "list_algorithms", "best_configs"],
        "web": True,
        "submit": {"type": "object", "properties": {"findings": {"type": "array", "items": {"type": "object", "properties": {"topic": {"type": "string"}, "title": {"type": "string"}, "summary": {"type": "string"}, "impact": {"type": "string"}, "sources": {"type": "array", "items": {"type": "string"}}}, "required": ["title", "summary", "impact", "sources"]}}}, "required": ["findings"]},
    },
    "arquitecto": {
        "mission": "Disenar configuraciones TLS que maximicen el puntaje total (seguridad pre y post cuantica, rendimiento, compatibilidad) usando hallazgos y el historial. Explora vecindarios con mutate y compare antes de proponer. Propone entre 3 y 6 configuraciones con justificacion.",
        "tools": ["list_algorithms", "presets", "best_configs", "search_findings", "simulate", "score", "compare", "mutate", "score_weights"],
        "submit": {"type": "object", "properties": {"configs": {"type": "array", "items": {"type": "object", "properties": {"config": CFG_ITEM, "rationale": {"type": "string"}}, "required": ["config", "rationale"]}}}, "required": ["configs"]},
    },
    "redteam": {
        "mission": "Romper las mejores configuraciones: busca ataques exitosos, combinaciones de flags fragiles, downgrade, HNDL, suplantacion post-CRQC, replay, amplificacion, fragmentacion. Reporta solo vulnerabilidades que hayas verificado con attack o attack_all, y propone ataques nuevos que el laboratorio aun no modela.",
        "tools": ["best_configs", "list_algorithms", "simulate", "attack", "attack_all", "mutate", "search_findings"],
        "submit": {"type": "object", "properties": {"verified": {"type": "array", "items": {"type": "object", "properties": {"config": CFG_ITEM, "kind": {"type": "string"}, "evidence": {"type": "string"}}, "required": ["config", "kind"]}}, "new_attack_ideas": {"type": "array", "items": {"type": "object", "properties": {"name": {"type": "string"}, "description": {"type": "string"}, "how_to_model": {"type": "string"}}}}}, "required": ["verified"]},
    },
    "juez": {
        "mission": "Ordenar las configuraciones candidatas del ciclo de mejor a peor considerando riesgo real para un banco (HNDL sobre datos de larga vida, compatibilidad con clientes, coste operativo). Usa score y compare. Indica desacuerdos con el juez determinista y propone ajustes de pesos.",
        "tools": ["score", "compare", "score_weights", "search_findings"],
        "submit": {"type": "object", "properties": {"ranking": {"type": "array", "items": {"type": "integer"}}, "critique": {"type": "string"}, "weight_suggestions": {"type": "object"}}, "required": ["ranking", "critique"]},
    },
    "laboratorista": {
        "mission": "Disenar y ejecutar experimentos controlados: barridos de un solo factor (kex, firma, suite, mTLS, 0-RTT, version minima), comparaciones pre vs post PQC, medicion de bytes/RTT/ms, y laboratorios didacticos reproducibles. Cada experimento con hipotesis, configs, resultados medidos y conclusion.",
        "tools": ["list_algorithms", "presets", "simulate", "score", "compare", "attack", "recent_experiments", "search_findings"],
        "submit": {"type": "object", "properties": {"experiments": {"type": "array", "items": {"type": "object", "properties": {"title": {"type": "string"}, "hypothesis": {"type": "string"}, "configs": {"type": "array", "items": CFG_ITEM}, "results": {"type": "array", "items": {"type": "object"}}, "conclusion": {"type": "string"}}, "required": ["title", "hypothesis", "configs", "conclusion"]}}}, "required": ["experiments"]},
    },
    "integrador": {
        "mission": "Convertir hallazgos e ideas de ataque en parches al codigo de PQCLab (nuevos algoritmos, ataques, metricas, pesos, tests). Lee los archivos antes de modificarlos. Entrega diffs unificados aplicables con git apply desde la raiz del proyecto (rutas a/... b/...), pequenos y con tests nuevos en tests/. Nunca toques pqclab_data.",
        "tools": ["list_files", "read_file", "search_findings", "list_patches", "run_tests", "list_algorithms"],
        "web": True,
        "submit": {"type": "object", "properties": {"patches": {"type": "array", "items": {"type": "object", "properties": {"title": {"type": "string"}, "rationale": {"type": "string"}, "diff": {"type": "string"}}, "required": ["title", "rationale", "diff"]}}}, "required": ["patches"]},
    },
    "tester": {
        "mission": "Validar parches en staging (validate_patch), correr la bateria de tests, y verificar invariantes del laboratorio: todos los presets completan handshake, HNDL rompe kex clasico y no rompe ML-KEM/hibrido, downgrade bloqueado en 1.3. Reporta fallos con causa.",
        "tools": ["list_patches", "validate_patch", "run_tests", "simulate", "attack", "presets"],
        "submit": {"type": "object", "properties": {"validated": {"type": "array", "items": {"type": "integer"}}, "failed": {"type": "array", "items": {"type": "object"}}, "invariants_ok": {"type": "boolean"}, "report": {"type": "string"}}, "required": ["invariants_ok", "report"]},
    },
    "deception": {
        "mission": "Disenar y desplegar senuelos TLS defensivos en localhost (endpoints que aceptan solo legacy, tarpit, alerta) y analizar capturas JA3/JA4 para distinguir escaneres de clientes legitimos. Solo defensa y deteccion: nunca acciones ofensivas contra terceros (hack-back prohibido).",
        "tools": ["deploy_decoy", "decoy_active", "decoy_hits", "parse_client_hello"],
        "submit": {"type": "object", "properties": {"decoys": {"type": "array", "items": {"type": "object"}}, "detections": {"type": "array", "items": {"type": "object"}}, "rules": {"type": "array", "items": {"type": "string"}}}, "required": ["decoys", "rules"]},
    },
}

SELF_PROMPT_SCHEMA = {"type": "object", "properties": {"prompt": {"type": "string"}, "hypothesis": {"type": "string"}, "success_metric": {"type": "string"}}, "required": ["prompt", "hypothesis", "success_metric"]}
REFLECT_SCHEMA = {"type": "object", "properties": {"add": {"type": "array", "items": {"type": "string"}}, "remove": {"type": "array", "items": {"type": "integer"}}, "note": {"type": "string"}}, "required": ["add", "remove", "note"]}


class Agent:
    def __init__(self, name, store, toolbox, llm=None, patience=2, max_rules=25):
        self.name, self.role = name, ROLES[name]
        self.store, self.tb, self.llm = store, toolbox, llm
        self.patience, self.max_rules = patience, max_rules

    def rules(self):
        return self.store.playbook(self.name)["rules"] or []

    def system(self):
        rules = self.rules()
        pb = "\n".join(f"{i}. {r}" for i, r in enumerate(rules)) or "(vacio)"
        return f"{BASE}\n\nROL: {self.name}\nMISION: {self.role['mission']}\n\nPLAYBOOK APRENDIDO (reglas propias de ciclos anteriores):\n{pb}"

    def brief(self, goal, context):
        return {
            "agent": self.name,
            "system": self.system(),
            "goal": goal,
            "context": context,
            "tools": self.role["tools"] + (["web_search"] if self.role.get("web") else []),
            "submit_schema": self.role["submit"],
            "recent_rewards": self.store.rewards(self.name, 5),
        }

    def self_prompt(self, goal, context):
        hist = self.store.rewards(self.name, 5)
        p = (
            f"OBJETIVO GLOBAL: {goal}\n\nCONTEXTO DEL CICLO:\n{json.dumps(context, ensure_ascii=False, default=str)[:9000]}\n\n"
            f"TUS RECOMPENSAS RECIENTES: {json.dumps(hist, default=str)[:2000]}\n\n"
            "Escribe el prompt de tarea que tu mismo ejecutaras a continuacion con tus herramientas. Debe ser especifico, medible, "
            "explorar algo distinto a lo ya intentado si la recompensa se estanco, y explotar lo que funciono si mejoro."
        )
        return self.llm.json(self.system(), p, SELF_PROMPT_SCHEMA)

    def act(self, prompt, log=None):
        return self.llm.run(self.system(), prompt, self.tb.subset(self.role["tools"]), self.tb.call, self.role["submit"], web=self.role.get("web", False), log=log)

    def reflect(self, task, result, reward):
        rules = self.rules()
        p = (
            f"TAREA: {json.dumps(task, ensure_ascii=False)[:3000]}\nRESULTADO: {json.dumps(result, ensure_ascii=False, default=str)[:6000]}\nRECOMPENSA: {reward}\n"
            f"PLAYBOOK ACTUAL: {json.dumps(rules, ensure_ascii=False)}\n\n"
            f"Actualiza tu playbook: agrega reglas accionables y verificables que aumenten la recompensa futura, elimina (por indice) las que no ayudaron. Maximo {self.max_rules} reglas."
        )
        upd = self.llm.json(self.system(), p, REFLECT_SCHEMA) or {"add": [], "remove": [], "note": ""}
        return self.update_playbook(upd.get("add", []), upd.get("remove", []), reward, upd.get("note", ""))

    def update_playbook(self, add, remove, reward, note=""):
        cur = self.store.playbook(self.name)
        if cur["version"]:
            self.store.set_playbook_reward(self.name, cur["version"], reward)
        recent = [r["reward"] for r in self.store.rewards(self.name, self.patience + 1)]
        best = self.store.best_playbook(self.name)
        if best and len(recent) > self.patience and all(r < (best["reward"] or 0) for r in recent[: self.patience]) and best["version"] != cur["version"]:
            v = self.store.save_playbook(self.name, best["rules"], None, f"rollback a v{best['version']}")
            return {"version": v, "rollback_to": best["version"]}
        rules = [r for i, r in enumerate(cur["rules"] or []) if i not in set(remove or [])]
        rules = (rules + [a for a in add or [] if a not in rules])[-self.max_rules:]
        v = self.store.save_playbook(self.name, rules, None, note)
        return {"version": v, "rules": len(rules)}
