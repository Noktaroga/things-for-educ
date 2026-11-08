import pytest

from pqclab import knowledge, learning, lab

# Config que provoca cada ataque (la ficha dice que la mitigacion lo detiene).
TRIGGER = {
    "hndl": "tls13_classic", "key_compromise": "legacy_tls10", "beast": "legacy_tls10", "sweet32": "tls11_3des",
    "bleichenbacher": "legacy_tls10", "quantum_impersonation": "tls13_hybrid", "amplification": "tls13_pqc_pure",
    "middlebox_fragmentation": "tls13_pqc_pure",
}
EXTRA = {
    "downgrade": {"version": "1.2", "kex": "x25519", "sig": "ecdsa_p256", "suite": "aes_128_gcm", "server_min_version": "1.0", "client_min_version": "1.0", "fallback_scsv": False},
    "rc4_bias": {"version": "1.2", "kex": "x25519", "sig": "ecdsa_p256", "suite": "rc4_128_sha"},
    "replay_0rtt": {"version": "1.3", "early_data": True, "anti_replay": False},
    "cert_tamper": {"verify_cert": False},
}


def trigger(k):
    return dict(lab.PRESETS[TRIGGER[k]]) if k in TRIGGER else dict(EXTRA[k])


def apply(cfg, changes):
    c = lab._base(cfg)
    for f, v in changes.items():
        c[f] = v
        c, _ = lab.adjust(c, f)
    return c


def test_every_attack_has_card():
    assert set(learning.ATAQUES) == set(lab.SCORE_WEIGHTS["attacks"])
    for k, a in learning.ATAQUES.items():
        assert 3 <= len(a["pasos"]) <= 4 and a["caso"]["nombre"] and a["mitigacion"], k


@pytest.mark.parametrize("k", list(learning.ATAQUES))
def test_mitigation_stops_attack(k):
    assert lab.attack(trigger(k), k)["success"], f"{k}: el disparador no es vulnerable"
    fixed = apply(trigger(k), learning.ATAQUES[k]["mitigacion"])
    assert not lab.attack(fixed, k)["success"], f"{k}: la mitigacion no lo detiene"


def test_knowledge_payload():
    k = knowledge.all_knowledge()
    assert k["ataques"] and k["glosario"]["PFS"] and k["donde"]["kex"]["x25519mlkem768"]["openssl"].endswith("X25519MLKEM768")


def test_diff_has_vulns_lists():
    d = lab.diff(lab.PRESETS["tls13_classic"], lab.PRESETS["tls13_hybrid"])
    assert "hndl" in d["vulnerabilidades"][0] and "hndl" not in d["vulnerabilidades"][1]
