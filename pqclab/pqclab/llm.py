import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
URL_RE = re.compile(r"https?://[^\s\)\]\}\"'<>]+")
BLOCKED = ["Bash", "Edit", "Write", "NotebookEdit", "MultiEdit", "Task", "Agent"]


def find_claude():
    b = os.getenv("PQCLAB_CLAUDE_BIN") or shutil.which("claude")
    return [b] if b else None


def clean_env():
    return {k: v for k, v in os.environ.items() if not k.startswith("ANTHROPIC_")}


def engine_status():
    b = find_claude()
    if not b:
        return {"ok": False, "engine": "claude_cli", "error": "Claude CLI no encontrado en PATH"}
    try:
        v = subprocess.run(b + ["--version"], capture_output=True, text=True, timeout=30, env=clean_env(), encoding="utf-8", errors="replace").stdout.strip()
        return {"ok": bool(v), "engine": "claude_cli", "version": v, "bin": b[0]}
    except (OSError, subprocess.TimeoutExpired) as e:
        return {"ok": False, "engine": "claude_cli", "error": str(e)}


def mcp_config(db):
    Path(db).parent.mkdir(parents=True, exist_ok=True)
    p = Path(db).resolve().parent / "claude_mcp.json"
    cfg = {"mcpServers": {"pqclab": {"command": sys.executable, "args": ["-m", "pqclab", "mcp"], "env": {"PQCLAB_DB": str(Path(db).resolve()), "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "utf-8"}}}}
    p.write_text(json.dumps(cfg, indent=2))
    return str(p)


def extract_json(text):
    blocks = re.findall(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    for b in reversed(blocks):
        try:
            return json.loads(b)
        except json.JSONDecodeError:
            pass
    end = text.rfind("}")
    while end != -1:
        depth = 0
        for i in range(end, -1, -1):
            if text[i] == "}":
                depth += 1
            elif text[i] == "{":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(text[i:end + 1])
                    except json.JSONDecodeError:
                        break
        end = text.rfind("}", 0, end)
    return None


class ClaudeCLI:
    def __init__(self, db="pqclab_data/pqclab.db", model=None, bin=None, timeout=None):
        self.bin = bin or find_claude()
        if not self.bin:
            raise SystemExit("Claude CLI no encontrado. Instala Claude Code e inicia sesion con: claude")
        self.db = os.getenv("PQCLAB_DB", db)
        self.model = model or os.getenv("PQCLAB_MODEL")
        self.timeout = timeout or int(os.getenv("PQCLAB_CLI_TIMEOUT", "1200"))
        self.usage = {"calls": 0, "turns": 0, "cost_usd_estimado": 0.0}

    def _cmd(self, tools, web, mcp, max_turns, resume):
        c = list(self.bin) + ["-p", "--output-format", "stream-json", "--verbose", "--max-turns", str(max_turns), "--disallowedTools", ",".join(BLOCKED)]
        if mcp:
            c += ["--mcp-config", mcp_config(self.db), "--strict-mcp-config"]
        else:
            c += ["--strict-mcp-config"]
        allowed = [f"mcp__pqclab__{t}" for t in tools] + (["WebSearch", "WebFetch"] if web else [])
        if allowed:
            c += ["--allowedTools", ",".join(allowed)]
        if self.model:
            c += ["--model", self.model]
        if resume:
            c += ["--resume", resume]
        return c

    def stream(self, prompt, tools=(), web=False, max_turns=24, resume=None, on_event=None):
        cmd = self._cmd(list(tools), web, bool(tools), max_turns, resume)
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", cwd=str(ROOT), env=clean_env())
        p.stdin.write(prompt)
        p.stdin.close()
        texts, tools_used, result = [], [], {}
        names = {}
        for line in p.stdout:
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            t = ev.get("type")
            if t == "assistant":
                for b in ev.get("message", {}).get("content", []):
                    if b.get("type") == "text" and b.get("text"):
                        texts.append(b["text"])
                        if on_event:
                            on_event("text", b["text"])
                    elif b.get("type") == "tool_use":
                        names[b.get("id")] = b.get("name", "")
                        tools_used.append({"tool": b.get("name"), "input": b.get("input")})
                        if on_event:
                            on_event("tool", {"tool": b.get("name", "").replace("mcp__pqclab__", ""), "input": b.get("input")})
            elif t == "user":
                for b in ev.get("message", {}).get("content", []) if isinstance(ev.get("message", {}).get("content"), list) else []:
                    if b.get("type") == "tool_result":
                        c = b.get("content")
                        s = c if isinstance(c, str) else json.dumps(c, ensure_ascii=False, default=str)
                        if on_event:
                            on_event("tool_result", {"tool": names.get(b.get("tool_use_id"), "").replace("mcp__pqclab__", ""), "output": s[:1500]})
                        texts.append("")
                        tools_used.append({"result": s[:4000]})
            elif t == "result":
                result = ev
        try:
            p.wait(timeout=self.timeout)
        except subprocess.TimeoutExpired:
            p.kill()
        err = p.stderr.read()[-2000:] if p.stderr else ""
        self.usage["calls"] += 1
        self.usage["turns"] += result.get("num_turns", 0) or 0
        self.usage["cost_usd_estimado"] = round(self.usage["cost_usd_estimado"] + (result.get("total_cost_usd") or 0), 4)
        final_text = result.get("result") or "\n".join(x for x in texts if x)
        if result.get("is_error") or (p.returncode and not final_text):
            if on_event:
                on_event("error", err or result.get("result") or f"exit {p.returncode}")
        return {"text": final_text, "all_text": "\n".join(x for x in texts if x), "tools": tools_used, "session_id": result.get("session_id"), "turns": result.get("num_turns"), "error": (err if p.returncode else None), "is_error": bool(result.get("is_error"))}

    def run(self, system, prompt, tools, call, submit_schema, web=False, max_steps=24, log=None):
        names = [t["name"] for t in tools]
        full = (
            f"{system}\n\n{prompt}\n\n"
            "HERRAMIENTAS: tienes las herramientas MCP del servidor pqclab (prefijo mcp__pqclab__). Usalas para verificar todo lo que afirmes."
            + (" Tambien puedes usar WebSearch y WebFetch para investigar." if web else "")
            + f"\n\nFORMATO DE ENTREGA OBLIGATORIO: termina tu respuesta con un unico bloque ```json``` que cumpla exactamente este JSON Schema:\n{json.dumps(submit_schema, ensure_ascii=False)}"
        )

        def ev(kind, data):
            if log and kind == "tool":
                log(data["tool"], data["input"], "")
            if log and kind == "tool_result":
                log(data["tool"] + ":resultado", {}, data["output"])

        r = self.stream(full, names, web, max_steps, on_event=ev)
        final = extract_json(r["text"]) or extract_json(r["all_text"])
        if final is None and r["session_id"]:
            r2 = self.stream("Tu respuesta no incluyo el bloque JSON valido. Responde ahora solo con el bloque ```json``` que cumple el schema indicado.", names, False, 2, resume=r["session_id"])
            final = extract_json(r2["text"])
        sources = [{"url": u.rstrip(".,;")} for u in dict.fromkeys(URL_RE.findall(r["all_text"] + "\n" + "\n".join(t.get("result", "") for t in r["tools"])))]
        return {"final": final, "sources": sources, "text": r["text"][-4000:], "steps": r["turns"], "session_id": r["session_id"], "error": r["error"]}

    def json(self, system, prompt, schema):
        full = f"{system}\n\n{prompt}\n\nResponde solo con un bloque ```json``` que cumpla este JSON Schema:\n{json.dumps(schema, ensure_ascii=False)}"
        r = self.stream(full, (), False, 2)
        return extract_json(r["text"])


LLM = ClaudeCLI
