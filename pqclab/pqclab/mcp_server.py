import inspect
import json
import os

try:
    from mcp.server.mcpserver import MCPServer as FastMCP
except ImportError:
    from mcp.server.fastmcp import FastMCP

from . import lab
from .agents import ROLES, Agent
from .pipeline import DEFAULT_GOAL, Pipeline, invariants, report
from .store import Store
from .toolbox import Toolbox

DB = os.getenv("PQCLAB_DB", "pqclab_data/pqclab.db")
store = Store(DB)
tb = Toolbox(store)
mcp = FastMCP("pqclab")
_pipe = {}


def _pipeline():
    if "p" not in _pipe:
        from .llm import ClaudeCLI
        _pipe["p"] = Pipeline(store, ClaudeCLI(DB), verbose=False)
    return _pipe["p"]


def _expose(name):
    spec = tb.specs[name]
    props = spec["input_schema"]["properties"]
    required = set(spec["input_schema"]["required"])

    tmap = {"object": dict, "array": list, "integer": int, "boolean": bool}
    params = [inspect.Parameter(k, inspect.Parameter.KEYWORD_ONLY, default=inspect.Parameter.empty if k in required else None, annotation=tmap.get(v.get("type"), str)) for k, v in props.items()]

    def wrapped(**kw):
        try:
            return json.loads(json.dumps(tb.handlers[name](**{k: v for k, v in kw.items() if v is not None}), default=str))
        except Exception as e:
            return {"error": f"{type(e).__name__}: {e}"}

    wrapped.__signature__ = inspect.Signature(params)
    wrapped.__name__ = name
    wrapped.__doc__ = spec["description"]
    mcp.tool(name=name, description=spec["description"])(wrapped)


for _n in tb.specs:
    _expose(_n)


@mcp.tool()
def agent_list() -> dict:
    """Agentes disponibles y su mision."""
    return {n: r["mission"] for n, r in ROLES.items()}


@mcp.tool()
def agent_brief(agent: str, goal: str = DEFAULT_GOAL) -> dict:
    """Modo host: devuelve system prompt con playbook, contexto, herramientas y esquema de entrega para que el cliente MCP (Claude) ejecute el rol y se autopromptee."""
    p = Pipeline(store, None, goal, verbose=False)
    return Agent(agent, store, tb).brief(goal, p.context())


@mcp.tool()
def agent_submit(agent: str, result: dict, task: str = "") -> dict:
    """Modo host: entrega el resultado de un rol ejecutado por el cliente MCP; calcula recompensa objetiva y la registra."""
    p = Pipeline(store, None, verbose=False)
    cycle = store.last_cycle() + 1
    store.event(cycle, agent, "host_task", {"task": task})
    store.event(cycle, agent, "result", {"final": result})
    reward, detail = getattr(p, f"_reward_{agent}")(cycle, result, {"sources": [{"url": u} for f in result.get("findings", []) for u in f.get("sources", [])]})
    store.add_reward(cycle, agent, reward, detail)
    return {"reward": reward, "detail": detail, "next": "llama agent_feedback con reglas nuevas para tu playbook"}


@mcp.tool()
def agent_feedback(agent: str, add: list, remove: list = None, reward: float = 0.0, note: str = "") -> dict:
    """Modo host: actualiza el playbook del agente (automejora) con rollback automatico si la recompensa cae."""
    return Agent(agent, store, tb).update_playbook(add, remove or [], reward, note)


@mcp.tool()
def agent_playbook(agent: str) -> dict:
    """Historial de versiones del playbook de un agente."""
    return {"actual": store.playbook(agent), "historial": store.playbook_history(agent)}


@mcp.tool()
def agent_run(agent: str, goal: str = DEFAULT_GOAL) -> dict:
    """Modo autonomo via Claude CLI: el agente se autopromptea, ejecuta herramientas, recibe recompensa y reflexiona."""
    p = _pipeline()
    p.goal = goal
    return p.run_agent(agent)


@mcp.tool()
def run_cycles(cycles: int = 1, goal: str = DEFAULT_GOAL) -> dict:
    """Modo autonomo via Claude CLI: ejecuta ciclos completos investigador-arquitecto-juez-redteam-laboratorista-integrador-tester."""
    p = _pipeline()
    p.goal = goal
    return p.run(cycles)


@mcp.tool()
def lab_report() -> dict:
    """Reporte consolidado: mejores configs, recompensas, playbooks, hallazgos, experimentos, parches."""
    return report(store)


@mcp.tool()
def lab_invariants() -> dict:
    """Verifica invariantes criptograficas del laboratorio."""
    return invariants()


@mcp.tool()
def approve_patch(patch_id: int) -> dict:
    """Aplica al proyecto un parche ya validado. Accion humana: confirmar antes de llamar."""
    return tb.approve_patch(patch_id)


@mcp.tool()
def events(limit: int = 30, agent: str = None) -> list:
    """Bitacora de eventos del pipeline."""
    return store.events(limit, agent)


def main():
    mcp.run()


if __name__ == "__main__":
    main()
