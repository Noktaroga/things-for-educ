import json
import time

from . import lab
from .agents import ROLES, Agent
from .store import Store
from .toolbox import Toolbox

DEFAULT_GOAL = (
    "Encontrar la configuracion TLS mas segura frente a adversarios clasicos y cuanticos (HNDL y suplantacion post-CRQC) "
    "sin degradar compatibilidad ni rendimiento de forma inaceptable para un banco, y mejorar continuamente el propio laboratorio."
)


def _kendall(a, b):
    pos = {x: i for i, x in enumerate(b)}
    pairs = [(x, y) for i, x in enumerate(a) for y in a[i + 1:] if x in pos and y in pos]
    if not pairs:
        return 0.0
    return sum(1 if pos[x] < pos[y] else -1 for x, y in pairs) / len(pairs)


class Pipeline:
    def __init__(self, store=None, llm=None, goal=DEFAULT_GOAL, verbose=True, research_every=2, integrate_every=2, deception_every=0):
        self.store = store or Store()
        self.tb = Toolbox(self.store)
        self.llm = llm
        self.goal = goal
        self.verbose = verbose
        self.research_every, self.integrate_every, self.deception_every = research_every, integrate_every, deception_every
        self.agents = {n: Agent(n, self.store, self.tb, llm) for n in ROLES}

    def say(self, *a):
        if self.verbose:
            print(f"[{time.strftime('%H:%M:%S')}]", *a, flush=True)

    def context(self, extra=None):
        ctx = {
            "best": [{"id": r["id"], "total": r["total"], "config": r["config"], "vulns": r["result"].get("vulnerabilities")} for r in self.store.best_configs(5)],
            "findings": [{"title": f["title"], "impact": f["impact"]} for f in self.store.findings(8)],
            "experiments": [{"title": e["title"], "conclusion": e["conclusion"]} for e in self.store.experiments(4)],
            "patches": self.store.patches()[-8:],
        }
        if not ctx["best"]:
            ctx["presets"] = lab.compare(list(lab.PRESETS.values()))
        ctx.update(extra or {})
        return ctx

    def step(self, name, cycle, extra=None):
        a = self.agents[name]
        ctx = self.context(extra)
        task = a.self_prompt(self.goal, ctx) or {"prompt": a.role["mission"], "hypothesis": "", "success_metric": "recompensa"}
        self.store.event(cycle, name, "self_prompt", task)
        self.say(name, "autoprompt:", (task or {}).get("hypothesis", "")[:140])
        prompt = f"{task['prompt']}\n\nHIPOTESIS: {task['hypothesis']}\nMETRICA DE EXITO: {task['success_metric']}\n\nCONTEXTO:\n{json.dumps(ctx, ensure_ascii=False, default=str)[:12000]}"
        res = a.act(prompt, log=lambda t, i, o: self.store.event(cycle, name, "tool", {"tool": t, "input": i, "output": o[:2000]}))
        self.store.event(cycle, name, "result", res)
        return task, res

    def finish(self, name, cycle, task, res, reward, detail):
        self.store.add_reward(cycle, name, reward, detail)
        upd = self.agents[name].reflect(task, (res or {}).get("final"), reward)
        self.store.event(cycle, name, "reflect", upd)
        self.say(name, f"recompensa={reward:.2f}", detail, "playbook", upd)

    def run_agent(self, name, cycle=None, extra=None):
        cycle = cycle or self.store.last_cycle() + 1
        task, res = self.step(name, cycle, extra)
        fn = getattr(self, f"_reward_{name}")
        reward, detail = fn(cycle, res.get("final") or {}, res)
        self.finish(name, cycle, task, res, reward, detail)
        return {"task": task, "result": res.get("final"), "reward": reward, "detail": detail, "sources": res.get("sources")}

    def _reward_investigador(self, cycle, out, res):
        new = 0
        web = {s["url"] for s in res.get("sources", [])}
        for f in out.get("findings", []):
            f["sources"] = [u for u in f.get("sources", []) if u] or list(web)[:3]
            if f["sources"] and self.store.add_finding(cycle, f):
                new += 1
        return float(new), {"nuevos": new, "fuentes_web": len(web)}

    def _reward_arquitecto(self, cycle, out, res):
        before = self.store.best_total()
        results = []
        for item in out.get("configs", []):
            try:
                s = lab.score(item["config"])
            except ValueError as e:
                results.append({"error": str(e)})
                continue
            s["rationale"] = item.get("rationale", "")
            self.store.add_config(cycle, "arquitecto", item["config"], s)
            results.append(s)
        valid = [r["total"] for r in results if "total" in r]
        best = max(valid, default=0)
        reward = (best - before) + 0.1 * (sum(valid) / len(valid) if valid else 0) - 2 * (len(results) - len(valid))
        self._cycle_candidates = [r for r in results if "total" in r]
        return round(reward, 3), {"mejor": best, "previo": before, "validas": len(valid), "invalidas": len(results) - len(valid)}

    def _reward_redteam(self, cycle, out, res):
        ok = 0
        for v in out.get("verified", []):
            try:
                if lab.attack(v["config"], v["kind"])["success"]:
                    ok += 1
            except (ValueError, KeyError):
                pass
        ideas = len(out.get("new_attack_ideas", []))
        return ok + 0.5 * ideas - 0.5 * (len(out.get("verified", [])) - ok), {"verificados": ok, "falsos": len(out.get("verified", [])) - ok, "ideas": ideas}

    def _reward_juez(self, cycle, out, res):
        cands = getattr(self, "_cycle_candidates", [])
        det = list(range(len(cands)))
        det.sort(key=lambda i: -cands[i]["total"])
        tau = _kendall(out.get("ranking", []), det)
        return round(1 + tau, 3), {"kendall_vs_determinista": tau}

    def _reward_laboratorista(self, cycle, out, res):
        n = 0
        for e in out.get("experiments", []):
            if e.get("configs"):
                e["results"] = e.get("results") or lab.compare(e["configs"])
                self.store.add_experiment(cycle, e)
                n += 1
        return float(n), {"experimentos": n}

    def _reward_integrador(self, cycle, out, res):
        ids = [self.store.add_patch(cycle, p["title"], p.get("rationale", ""), p["diff"]) for p in out.get("patches", []) if p.get("diff")]
        passed = sum(1 for i in ids if self.tb.validate_patch(i).get("ok"))
        return passed * 2 - (len(ids) - passed) * 0.5, {"parches": ids, "validados": passed}

    def _reward_tester(self, cycle, out, res):
        inv = invariants()
        agree = inv["ok"] == bool(out.get("invariants_ok"))
        return (1.0 if agree else -1.0) + 0.5 * len(out.get("validated", [])), {"invariantes_reales": inv["ok"], "coincide": agree}

    def _reward_deception(self, cycle, out, res):
        from . import decoy
        return float(len(decoy.active())) + 0.2 * len(out.get("rules", [])), {"activos": len(decoy.active()), "reglas": len(out.get("rules", []))}

    def cycle(self, n):
        self.say(f"=== ciclo {n} ===")
        self._cycle_candidates = []
        if self.research_every and n % self.research_every == 1 % self.research_every:
            self.run_agent("investigador", n)
        self.run_agent("arquitecto", n)
        if self._cycle_candidates:
            self.run_agent("juez", n, {"candidatos": [{"idx": i, "config": c["config"], "total": c["total"], "vulns": c["vulnerabilities"]} for i, c in enumerate(self._cycle_candidates)]})
        self.run_agent("redteam", n)
        self.run_agent("laboratorista", n)
        if self.integrate_every and n % self.integrate_every == 0:
            self.run_agent("integrador", n)
            self.run_agent("tester", n)
        if self.deception_every and n % self.deception_every == 0:
            self.run_agent("deception", n)
        best = self.store.best_configs(1)
        self.say("mejor:", best[0]["total"] if best else None, best[0]["config"] if best else None)
        self.say("tokens:", self.llm.usage)

    def run(self, cycles=1):
        start = self.store.last_cycle() + 1
        for n in range(start, start + cycles):
            self.cycle(n)
        return report(self.store)


def invariants():
    out = {}
    for name, cfg in lab.PRESETS.items():
        out[f"handshake_{name}"] = lab.simulate(cfg)["handshake_ok"]
    out["hndl_rompe_clasico"] = lab.attack(lab.PRESETS["tls13_classic"], "hndl")["success"]
    out["hndl_no_rompe_hibrido"] = not lab.attack(lab.PRESETS["tls13_hybrid"], "hndl")["success"]
    out["hndl_no_rompe_mlkem"] = not lab.attack(lab.PRESETS["tls13_pqc_pure"], "hndl")["success"]
    out["downgrade_bloqueado_13"] = not lab.attack(dict(lab.PRESETS["tls13_classic"], server_min_version="1.0", client_min_version="1.0", fallback_scsv=False), "downgrade")["success"]
    out["ok"] = all(out.values())
    return out


def report(store):
    agents = {}
    for n in ROLES:
        rw = store.rewards(n, 10)
        if rw:
            agents[n] = {"recompensas": [r["reward"] for r in reversed(rw)], "playbook_v": store.playbook(n)["version"], "reglas": store.playbook(n)["rules"]}
    return {
        "mejores": [{"total": r["total"], "config": r["config"], "vulns": r["result"].get("vulnerabilities"), "seguridad": r["result"].get("security")} for r in store.best_configs(5)],
        "agentes": agents,
        "hallazgos": [{"titulo": f["title"], "impacto": f["impact"], "fuentes": f["sources"]} for f in store.findings(10)],
        "experimentos": [{"titulo": e["title"], "conclusion": e["conclusion"]} for e in store.experiments(5)],
        "parches": store.patches(),
    }
