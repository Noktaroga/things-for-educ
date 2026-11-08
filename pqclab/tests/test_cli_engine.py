import os
import sys
from pathlib import Path

from pqclab import webapi
from pqclab.llm import ClaudeCLI, extract_json

FAKE = [sys.executable, str(Path(__file__).parent / "fake_claude.py")]


def test_extract_json():
    assert extract_json('texto ```json\n{"a": 1}\n``` fin') == {"a": 1}
    assert extract_json('x {"b": {"c": 2}} y') == {"b": {"c": 2}}
    assert extract_json("nada") is None


def test_cli_run_with_tools(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "no-debe-llegar")
    llm = ClaudeCLI(str(tmp_path / "t.db"), bin=FAKE)
    logs = []
    r = llm.run("sys", "dame configs", [{"name": "score"}], None, {"type": "object"}, log=lambda t, i, o: logs.append(t))
    assert r["final"]["configs"][0]["config"]["kex"] == "x25519mlkem768"
    assert "score" in logs
    assert any("example.org" in s["url"] for s in r["sources"])
    assert (tmp_path / "claude_mcp.json").exists()


def test_cli_json(tmp_path):
    assert ClaudeCLI(str(tmp_path / "t.db"), bin=FAKE).json("s", "p", {"type": "object"})["hypothesis"] == "h"


def test_webapi():
    assert "kex" in webapi.dispatch("/api/catalog")
    assert webapi.dispatch("/api/score", {"config": {"version": "1.2", "kex": "mlkem768"}})["error"]
    assert webapi.dispatch("/api/nada")["error"]
