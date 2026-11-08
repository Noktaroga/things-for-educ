import shutil
import socket
import subprocess
import time

import pytest

from pqclab import decoy, lab
from pqclab.pipeline import invariants


@pytest.mark.parametrize("name", list(lab.PRESETS))
def test_presets_handshake(name):
    r = lab.simulate(lab.PRESETS[name])
    assert r["handshake_ok"], r["checks"]


@pytest.mark.parametrize("cfg", [
    {"version": "1.3", "kex": "x25519mlkem768", "sig": "mldsa65", "mtls": True},
    {"version": "1.2", "kex": "secp256r1", "sig": "rsa_pss_2048", "suite": "chacha20_poly1305", "mtls": True},
    {"version": "1.2", "kex": "x25519", "sig": "ecdsa_p256", "suite": "rc4_128_sha"},
    {"version": "1.1", "kex": "rsa", "sig": "rsa_pkcs1_2048", "suite": "aes_128_cbc_sha"},
    {"version": "1.3", "kex": "secp384r1mlkem1024", "sig": "ecdsa_p256_mldsa65", "suite": "chacha20_poly1305", "early_data": True},
])
def test_variants(cfg):
    assert lab.simulate(cfg)["handshake_ok"]


def test_invariants():
    assert invariants()["ok"]


def test_hndl_recovers_plaintext_classic():
    r = lab.attack(lab.PRESETS["tls12_ecdhe"], "hndl")
    assert r["success"] and "Authorization" in r["evidence"]["texto_recuperado"]


def test_rsa_no_pfs():
    assert lab.attack(lab.PRESETS["legacy_tls10"], "key_compromise")["success"]
    assert not lab.attack(lab.PRESETS["tls13_classic"], "key_compromise")["success"]


def test_beast_iv_chaining():
    assert lab.attack(lab.PRESETS["legacy_tls10"], "beast")["success"]


def test_downgrade():
    assert lab.attack(lab.PRESETS["legacy_tls10"] | {"version": "1.2", "kex": "x25519", "suite": "aes_128_gcm", "sig": "ecdsa_p256"}, "downgrade")["success"]


def test_bleichenbacher_oracle():
    assert lab.attack(lab.PRESETS["legacy_tls10"], "bleichenbacher")["success"]
    assert not lab.attack(lab.PRESETS["legacy_tls10"] | {"constant_time_rsa": True}, "bleichenbacher")["success"]


def test_cert_tamper():
    assert not lab.attack(lab.PRESETS["tls13_classic"], "cert_tamper")["success"]
    assert lab.attack(lab.PRESETS["tls13_classic"] | {"verify_cert": False}, "cert_tamper")["success"]


def test_invalid_config():
    with pytest.raises(ValueError):
        lab.normalize({"version": "1.2", "kex": "mlkem768"})


def test_score_order():
    assert lab.score(lab.PRESETS["tls13_hybrid"])["security"] > lab.score(lab.PRESETS["tls13_classic"])["security"]


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


@pytest.mark.skipif(not shutil.which("openssl"), reason="sin openssl")
def test_decoy_captures_openssl():
    port = _free_port()
    log = f"/tmp/pqclab_test_hits_{port}.jsonl"
    decoy.deploy(port, "alert", log=log)
    subprocess.run(["openssl", "s_client", "-connect", f"127.0.0.1:{port}", "-servername", "banco.lab"], input=b"", capture_output=True, timeout=10)
    time.sleep(0.3)
    h = decoy.hits(log=log)
    decoy.stop(port)
    assert h and h[-1]["tls"] and h[-1]["sni"] == "banco.lab" and len(h[-1]["ja3"]) == 32
