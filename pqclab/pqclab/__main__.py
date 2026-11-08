import argparse
import json
import sys

from . import decoy, lab
from .pipeline import DEFAULT_GOAL, Pipeline, invariants, report
from .agents import ROLES
from .store import Store
from .toolbox import Toolbox


def out(x):
    print(json.dumps(lab.public(x), indent=2, ensure_ascii=False, default=str))


def cfg_arg(s):
    if s in lab.PRESETS:
        return lab.PRESETS[s]
    return json.loads(s)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pqclab")
    ap.add_argument("--db", default="pqclab_data/pqclab.db")
    sp = ap.add_subparsers(dest="cmd", required=True)
    r = sp.add_parser("run")
    r.add_argument("--cycles", type=int, default=1)
    r.add_argument("--goal", default=DEFAULT_GOAL)
    r.add_argument("--research-every", type=int, default=2)
    r.add_argument("--integrate-every", type=int, default=2)
    r.add_argument("--deception-every", type=int, default=0)
    a = sp.add_parser("agent")
    a.add_argument("name", choices=list(ROLES))
    a.add_argument("--goal", default=DEFAULT_GOAL)
    rs = sp.add_parser("research")
    rs.add_argument("topic")
    for c in ("simulate", "score", "attack-all"):
        p = sp.add_parser(c)
        p.add_argument("config")
    at = sp.add_parser("attack")
    at.add_argument("config")
    at.add_argument("kind", choices=list(lab.SCORE_WEIGHTS["attacks"]))
    cp = sp.add_parser("compare")
    cp.add_argument("configs", nargs="*")
    sp.add_parser("presets")
    sp.add_parser("catalog")
    sp.add_parser("invariants")
    sp.add_parser("report")
    kl = sp.add_parser("keylog")
    kl.add_argument("config")
    dc = sp.add_parser("decoy")
    dc.add_argument("port", type=int)
    dc.add_argument("--profile", default="alert", choices=decoy.PROFILES)
    dc.add_argument("--host", default="127.0.0.1")
    sp.add_parser("hits")
    pr = sp.add_parser("probe")
    pr.add_argument("port", type=int)
    pr.add_argument("--host", default="127.0.0.1")
    pr.add_argument("--tls", default="1.0", choices=["1.0", "1.1", "1.2", "1.3"])
    pt = sp.add_parser("patches")
    pt.add_argument("--status")
    sh = sp.add_parser("show-patch")
    sh.add_argument("id", type=int)
    vp = sp.add_parser("validate")
    vp.add_argument("id", type=int)
    apv = sp.add_parser("approve")
    apv.add_argument("id", type=int)
    pb = sp.add_parser("playbook")
    pb.add_argument("name", choices=list(ROLES))
    rb = sp.add_parser("rollback")
    rb.add_argument("name", choices=list(ROLES))
    rb.add_argument("version", type=int)
    ev = sp.add_parser("events")
    ev.add_argument("--agent")
    ev.add_argument("--limit", type=int, default=30)
    sp.add_parser("mcp")
    ak = sp.add_parser("ask")
    ak.add_argument("question")
    ak.add_argument("--config")
    sp.add_parser("engine")
    ui = sp.add_parser("ui")
    ui.add_argument("--port", type=int, default=8765)
    ui.add_argument("--no-browser", action="store_true")
    args = ap.parse_args(argv)
    store = Store(args.db)
    tb = Toolbox(store)

    def pipe(**kw):
        from .llm import ClaudeCLI
        return Pipeline(store, ClaudeCLI(args.db), **kw)

    c = args.cmd
    if c == "run":
        out(pipe(goal=args.goal, research_every=args.research_every, integrate_every=args.integrate_every, deception_every=args.deception_every).run(args.cycles))
    elif c == "agent":
        p = pipe(goal=args.goal)
        out(p.run_agent(args.name))
    elif c == "research":
        p = pipe(goal=f"Investigar a fondo: {args.topic}")
        out(p.run_agent("investigador", extra={"tema_prioritario": args.topic}))
    elif c == "simulate":
        out(lab.simulate(cfg_arg(args.config)))
    elif c == "score":
        out(lab.score(cfg_arg(args.config)))
    elif c == "attack-all":
        out(lab.attack_all(cfg_arg(args.config)))
    elif c == "attack":
        out(lab.attack(cfg_arg(args.config), args.kind))
    elif c == "compare":
        out([{k: v for k, v in x.items() if k in ("total", "security", "performance", "compatibility", "vulnerabilities", "config", "error")} for x in lab.compare([cfg_arg(x) for x in args.configs] or list(lab.PRESETS.values()))])
    elif c == "presets":
        out(lab.PRESETS)
    elif c == "catalog":
        out(lab.catalog())
    elif c == "invariants":
        out(invariants())
    elif c == "report":
        out(report(store))
    elif c == "keylog":
        print("\n".join(lab.simulate(cfg_arg(args.config))["keylog"]))
    elif c == "decoy":
        out(decoy.deploy(args.port, args.profile, args.host))
        try:
            import time
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
    elif c == "hits":
        out(decoy.hits())
    elif c == "probe":
        out(decoy.probe(args.port, args.tls, args.host))
        out(decoy.hits(1))
    elif c == "patches":
        out(store.patches(args.status))
    elif c == "show-patch":
        p = store.patch(args.id)
        print(p["diff"] if p else "no existe")
    elif c == "validate":
        out(tb.validate_patch(args.id))
    elif c == "approve":
        out(tb.approve_patch(args.id))
    elif c == "playbook":
        out({"actual": store.playbook(args.name), "historial": store.playbook_history(args.name)})
    elif c == "rollback":
        old = store.playbook(args.name, args.version)
        if not old.get("id"):
            raise SystemExit(f"version {args.version} no existe para {args.name}")
        out({"version": store.save_playbook(args.name, old["rules"], None, f"rollback manual a v{args.version}")})
    elif c == "events":
        out(store.events(args.limit, args.agent))
    elif c == "ui":
        from .ui_server import serve
        serve(args.port, store, not args.no_browser)
    elif c == "ask":
        from .llm import ClaudeCLI
        from .tutor import ask

        def ev(k, d):
            if k == "tool":
                print(f"[herramienta] {d['tool']}", flush=True)
            elif k == "error":
                print(f"[error] {d}", flush=True)

        ctx = {"config": cfg_arg(args.config)} if args.config else None
        r = ask(args.question, ctx, None, ev, ClaudeCLI(args.db))
        print(r["answer"])
    elif c == "engine":
        from .llm import engine_status
        out(engine_status())
    elif c == "mcp":
        from .mcp_server import main as m
        m()


if __name__ == "__main__":
    main(sys.argv[1:])
