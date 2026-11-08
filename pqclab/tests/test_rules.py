from pqclab import knowledge, lab, webapi


def test_every_option_has_knowledge():
    for f, vals in lab.field_values().items():
        for v in vals:
            assert knowledge.ficha(f, v).get("que_hace"), (f, v)


def test_options_block_invalid():
    o = {x["value"]: x for x in lab.options({"version": "1.2"})["kex"]}
    assert not o["mlkem768"]["ok"] and o["mlkem768"]["motivos"]
    assert o["x25519"]["ok"]
    e = {x["value"]: x for x in lab.options({"version": "1.2"})["early_data"]}
    assert not e[True]["ok"]


def test_adjust_on_version_change():
    c, cambios = lab.adjust({"version": "1.2", "kex": "x25519mlkem768", "sig": "mldsa65", "early_data": True}, "version")
    assert not lab.violations(c)
    assert {x["campo"] for x in cambios} >= {"kex", "sig", "early_data"}


def test_all_valid_after_adjust_any_field():
    for name, base in lab.PRESETS.items():
        for f, opts in lab.options(base).items():
            for o in opts:
                if o["ok"]:
                    c, _ = lab.adjust(dict(base, **{f: o["value"]}), f)
                    assert not lab.violations(c), (name, f, o["value"], c)


def test_change_and_diff_routes():
    r = webapi.dispatch("/api/change", {"config": dict(lab.PRESETS["tls13_hybrid"], version="1.2"), "field": "version"})
    assert r["config"]["kex"] == "x25519" and r["cambios"] and r["ficha"]["aporta"]
    d = webapi.dispatch("/api/diff", {"old": lab.PRESETS["tls13_classic"], "new": lab.PRESETS["tls13_hybrid"]})
    assert "hndl" in d["vulnerabilidades_eliminadas"]
