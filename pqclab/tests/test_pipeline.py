import os

import pytest

from pqclab import lab
from pqclab.pipeline import Pipeline
from pqclab.store import Store


class FakeLLM:
    def __init__(self):
        self.usage = {"calls": 0}

    def json(self, system, prompt, schema):
        self.usage["calls"] += 1
        if "prompt" in schema["properties"]:
            return {"prompt": "tarea", "hypothesis": "h", "success_metric": "m"}
        return {"add": ["regla"], "remove": [], "note": "n"}

    def run(self, system, prompt, tools, call, schema, web=False, max_steps=24, log=None):
        self.usage["calls"] += 1
        call("score", {"config": lab.PRESETS["tls13_hybrid"]})
        keys = schema["properties"]
        if "findings" in keys:
            final = {"findings": [{"title": "X25519MLKEM768 por defecto", "summary": "s", "impact": "i", "sources": ["https://example.org"]}]}
        elif "configs" in keys:
            final = {"configs": [{"config": lab.PRESETS["tls13_hybrid"], "rationale": "r"}, {"config": lab.PRESETS["tls13_classic"], "rationale": "r"}]}
        elif "ranking" in keys:
            final = {"ranking": [0, 1], "critique": "c"}
        elif "verified" in keys:
            final = {"verified": [{"config": lab.PRESETS["tls13_classic"], "kind": "hndl"}], "new_attack_ideas": []}
        elif "experiments" in keys:
            final = {"experiments": [{"title": "kex", "hypothesis": "h", "configs": [lab.PRESETS["tls13_classic"], lab.PRESETS["tls13_hybrid"]], "conclusion": "c"}]}
        elif "patches" in keys:
            final = {"patches": [{"title": "noop", "rationale": "r", "diff": "--- a/tests/test_noop.py\n+++ b/tests/test_noop.py\n@@ -0,0 +1,2 @@\n+def test_noop():\n+    assert True\n".replace("--- a/tests/test_noop.py", "--- /dev/null")}]}
        elif "invariants_ok" in keys:
            final = {"invariants_ok": True, "report": "ok", "validated": []}
        else:
            final = {"decoys": [], "rules": []}
        return {"final": final, "sources": [], "text": "", "steps": 1}


@pytest.mark.skipif(bool(os.getenv("PQCLAB_NESTED")), reason="anidado")
def test_full_cycle(tmp_path):
    p = Pipeline(Store(str(tmp_path / "t.db")), FakeLLM(), verbose=False, research_every=1, integrate_every=1)
    rep = p.run(1)
    assert rep["mejores"][0]["config"]["kex"] == "x25519mlkem768"
    assert set(rep["agentes"]) >= {"investigador", "arquitecto", "juez", "redteam", "laboratorista", "integrador", "tester"}
    assert p.store.playbook("arquitecto")["rules"] == ["regla"]
    assert p.store.patches()[0]["status"] == "validated"
