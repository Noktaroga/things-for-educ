import json
import sys

prompt = sys.stdin.read()
args = sys.argv[1:]
assert "-p" in args and "stream-json" in args
assert not any(k.startswith("ANTHROPIC_") for k in __import__("os").environ)
emit = lambda o: print(json.dumps(o), flush=True)
emit({"type": "system", "subtype": "init"})
if "--allowedTools" in args:
    emit({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t1", "name": "mcp__pqclab__score", "input": {"config": {"kex": "x25519"}}}]}})
    emit({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": "{\"total\": 73} https://example.org/x"}]}})
body = {"configs": [{"config": {"version": "1.3", "kex": "x25519mlkem768"}, "rationale": "r"}]} if "configs" in prompt else {"prompt": "p", "hypothesis": "h", "success_metric": "m"}
text = "Listo.\n```json\n" + json.dumps(body) + "\n```"
emit({"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}})
emit({"type": "result", "subtype": "success", "result": text, "session_id": "s1", "num_turns": 2, "total_cost_usd": 0.01, "is_error": False})
