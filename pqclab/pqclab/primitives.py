import hashlib
import hmac
import struct

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, padding, rsa, x25519
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM, ChaCha20Poly1305
from kyber_py.ml_kem import ML_KEM_512, ML_KEM_768, ML_KEM_1024
from dilithium_py.ml_dsa import ML_DSA_44, ML_DSA_65, ML_DSA_87

try:
    from cryptography.hazmat.decrepit.ciphers.algorithms import ARC4, TripleDES
except ImportError:
    ARC4 = getattr(algorithms, "ARC4", None)
    TripleDES = getattr(algorithms, "TripleDES", None)

QVAULT = {}

X962 = (serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
DER = (serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)


def u8(n):
    return struct.pack(">B", n)


def u16(n):
    return struct.pack(">H", n)


def u24(n):
    return struct.pack(">I", n)[1:]


def v8(b):
    return u8(len(b)) + b


def v16(b):
    return u16(len(b)) + b


def v24(b):
    return u24(len(b)) + b


def hsmsg(t, body):
    return u8(t) + v24(body)


def p_hash(h, secret, seed, n):
    out, a = b"", seed
    while len(out) < n:
        a = hmac.new(secret, a, h).digest()
        out += hmac.new(secret, a + seed, h).digest()
    return out[:n]


def prf(version, secret, label, seed, n, h=hashlib.sha256):
    if version in ("1.0", "1.1"):
        half = (len(secret) + 1) // 2
        a = p_hash(hashlib.md5, secret[:half], label + seed, n)
        b = p_hash(hashlib.sha1, secret[-half:], label + seed, n)
        return bytes(x ^ y for x, y in zip(a, b))
    return p_hash(h, secret, label + seed, n)


def hkdf_extract(h, salt, ikm):
    hl = h().digest_size
    return hmac.new(salt or b"\x00" * hl, ikm, h).digest()


def hkdf_expand(h, prk, info, n):
    out, t, i = b"", b"", 1
    while len(out) < n:
        t = hmac.new(prk, t + info + bytes([i]), h).digest()
        out += t
        i += 1
    return out[:n]


def expand_label(h, secret, label, ctx, n):
    return hkdf_expand(h, secret, u16(n) + v8(b"tls13 " + label) + v8(ctx), n)


def derive_secret(h, secret, label, transcript):
    return expand_label(h, secret, label, h(transcript).digest(), h().digest_size)


class ClassicKex:
    pq = False

    def __init__(self, name, group, curve, clen):
        self.name, self.group, self.curve = name, group, curve
        self.client_len = self.server_len = clen

    def _gen(self):
        if self.curve is None:
            k = x25519.X25519PrivateKey.generate()
            pub = k.public_key().public_bytes_raw()
        else:
            k = ec.generate_private_key(self.curve)
            pub = k.public_key().public_bytes(*X962)
        QVAULT[pub] = k
        return k, pub

    def _ex(self, k, pub):
        if self.curve is None:
            return k.exchange(x25519.X25519PublicKey.from_public_bytes(pub))
        return k.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(self.curve, pub))

    def client(self):
        return self._gen()

    def server(self, share):
        k, pub = self._gen()
        return pub, self._ex(k, share)

    def finish(self, st, share):
        return self._ex(st, share)

    def quantum_break(self, cshare, sshare):
        k = QVAULT.get(cshare)
        return self._ex(k, sshare) if k else None


class MLKEMKex:
    pq = True

    def __init__(self, name, group, impl, clen, slen):
        self.name, self.group, self.impl = name, group, impl
        self.client_len, self.server_len = clen, slen

    def client(self):
        ek, dk = self.impl.keygen()
        return dk, ek

    def server(self, share):
        key, ct = self.impl.encaps(share)
        return ct, key

    def finish(self, dk, ct):
        return self.impl.decaps(dk, ct)

    def quantum_break(self, cshare, sshare):
        return None


class HybridKex:
    pq = True

    def __init__(self, name, group, first, second):
        self.name, self.group, self.parts = name, group, (first, second)
        self.client_len = first.client_len + second.client_len
        self.server_len = first.server_len + second.server_len

    def _split(self, b, attr):
        n = getattr(self.parts[0], attr)
        return b[:n], b[n:]

    def client(self):
        s1, p1 = self.parts[0].client()
        s2, p2 = self.parts[1].client()
        return (s1, s2), p1 + p2

    def server(self, share):
        c1, c2 = self._split(share, "client_len")
        p1, k1 = self.parts[0].server(c1)
        p2, k2 = self.parts[1].server(c2)
        return p1 + p2, k1 + k2

    def finish(self, st, share):
        s1, s2 = self._split(share, "server_len")
        return self.parts[0].finish(st[0], s1) + self.parts[1].finish(st[1], s2)

    def quantum_break(self, cshare, sshare):
        c1, c2 = self._split(cshare, "client_len")
        s1, s2 = self._split(sshare, "server_len")
        a = self.parts[0].quantum_break(c1, s1)
        b = self.parts[1].quantum_break(c2, s2)
        return a + b if a is not None and b is not None else None

    def partial_break(self, cshare, sshare):
        c1, c2 = self._split(cshare, "client_len")
        s1, s2 = self._split(sshare, "server_len")
        return [p.name for p, c, s in ((self.parts[0], c1, s1), (self.parts[1], c2, s2)) if p.quantum_break(c, s) is not None]


_X = ClassicKex("x25519", 0x001D, None, 32)
_P256 = ClassicKex("secp256r1", 0x0017, ec.SECP256R1(), 65)
_P384 = ClassicKex("secp384r1", 0x0018, ec.SECP384R1(), 97)
_K512 = MLKEMKex("mlkem512", 0x0200, ML_KEM_512, 800, 768)
_K768 = MLKEMKex("mlkem768", 0x0201, ML_KEM_768, 1184, 1088)
_K1024 = MLKEMKex("mlkem1024", 0x0202, ML_KEM_1024, 1568, 1568)

KEX = {
    "x25519": _X,
    "secp256r1": _P256,
    "secp384r1": _P384,
    "mlkem512": _K512,
    "mlkem768": _K768,
    "mlkem1024": _K1024,
    "x25519mlkem768": HybridKex("x25519mlkem768", 0x11EC, _K768, _X),
    "secp256r1mlkem768": HybridKex("secp256r1mlkem768", 0x11EB, _P256, _K768),
    "secp384r1mlkem1024": HybridKex("secp384r1mlkem1024", 0x11ED, _P384, _K1024),
}
CLASSIC_KEX = ("x25519", "secp256r1", "secp384r1")


class Sig:
    def __init__(self, name, scheme, kind, pq, impl=None):
        self.name, self.scheme, self.kind, self.pq, self.impl = name, scheme, kind, pq, impl

    def keygen(self):
        if self.kind in ("rsa_pkcs1", "rsa_pss"):
            sk = rsa.generate_private_key(65537, self.impl)
            pkb = sk.public_key().public_bytes(*DER)
            QVAULT[pkb] = sk
            return sk, pkb
        if self.kind == "ecdsa":
            sk = ec.generate_private_key(self.impl)
            pkb = sk.public_key().public_bytes(*X962)
            QVAULT[pkb] = sk
            return sk, pkb
        if self.kind == "ed25519":
            sk = ed25519.Ed25519PrivateKey.generate()
            pkb = sk.public_key().public_bytes_raw()
            QVAULT[pkb] = sk
            return sk, pkb
        if self.kind == "mldsa":
            pk, sk = self.impl.keygen()
            return sk, pk
        a, b = self.impl
        ska, pka = a.keygen()
        skb, pkb = b.keygen()
        return (ska, skb), v16(pka) + v16(pkb)

    def load_pk(self, pkb):
        if self.kind in ("rsa_pkcs1", "rsa_pss"):
            return serialization.load_der_public_key(pkb)
        if self.kind == "ecdsa":
            return ec.EllipticCurvePublicKey.from_encoded_point(self.impl, pkb)
        if self.kind == "ed25519":
            return ed25519.Ed25519PublicKey.from_public_bytes(pkb)
        if self.kind == "mldsa":
            return pkb
        la = int.from_bytes(pkb[:2], "big")
        a, b = self.impl
        return a.load_pk(pkb[2:2 + la]), b.load_pk(pkb[4 + la:])

    def sign(self, sk, m):
        if self.kind == "rsa_pkcs1":
            return sk.sign(m, padding.PKCS1v15(), hashes.SHA256())
        if self.kind == "rsa_pss":
            return sk.sign(m, padding.PSS(padding.MGF1(hashes.SHA256()), 32), hashes.SHA256())
        if self.kind == "ecdsa":
            return sk.sign(m, ec.ECDSA(hashes.SHA256()))
        if self.kind == "ed25519":
            return sk.sign(m)
        if self.kind == "mldsa":
            return self.impl.sign(sk, m)
        a, b = self.impl
        return v16(a.sign(sk[0], m)) + v16(b.sign(sk[1], m))

    def verify(self, pk, m, s):
        try:
            if self.kind == "rsa_pkcs1":
                pk.verify(s, m, padding.PKCS1v15(), hashes.SHA256())
            elif self.kind == "rsa_pss":
                pk.verify(s, m, padding.PSS(padding.MGF1(hashes.SHA256()), 32), hashes.SHA256())
            elif self.kind == "ecdsa":
                pk.verify(s, m, ec.ECDSA(hashes.SHA256()))
            elif self.kind == "ed25519":
                pk.verify(s, m)
            elif self.kind == "mldsa":
                return bool(self.impl.verify(pk, m, s))
            else:
                la = int.from_bytes(s[:2], "big")
                a, b = self.impl
                return a.verify(pk[0], m, s[2:2 + la]) and b.verify(pk[1], m, s[4 + la:])
            return True
        except (InvalidSignature, ValueError, IndexError):
            return False

    def quantum_forgeable(self):
        if self.kind == "composite":
            return all(p.quantum_forgeable() for p in self.impl)
        return not self.pq


_ECDSA = Sig("ecdsa_p256", 0x0403, "ecdsa", False, ec.SECP256R1())
_MLDSA65 = Sig("mldsa65", 0x0905, "mldsa", True, ML_DSA_65)

SIGS = {
    "rsa_pkcs1_2048": Sig("rsa_pkcs1_2048", 0x0401, "rsa_pkcs1", False, 2048),
    "rsa_pss_2048": Sig("rsa_pss_2048", 0x0804, "rsa_pss", False, 2048),
    "rsa_pss_3072": Sig("rsa_pss_3072", 0x0804, "rsa_pss", False, 3072),
    "ecdsa_p256": _ECDSA,
    "ed25519": Sig("ed25519", 0x0807, "ed25519", False),
    "mldsa44": Sig("mldsa44", 0x0904, "mldsa", True, ML_DSA_44),
    "mldsa65": _MLDSA65,
    "mldsa87": Sig("mldsa87", 0x0906, "mldsa", True, ML_DSA_87),
    "ecdsa_p256_mldsa65": Sig("ecdsa_p256_mldsa65", 0xFE00, "composite", True, (_ECDSA, _MLDSA65)),
}

SUITES = {
    "aes_128_gcm": {"type": "aead", "key": 16, "hash": hashlib.sha256, "impl": AESGCM},
    "aes_256_gcm": {"type": "aead", "key": 32, "hash": hashlib.sha384, "impl": AESGCM},
    "chacha20_poly1305": {"type": "aead", "key": 32, "hash": hashlib.sha256, "impl": ChaCha20Poly1305},
    "aes_128_cbc_sha": {"type": "cbc", "key": 16, "block": 16, "mac": 20, "hash": hashlib.sha256, "impl": algorithms.AES},
    "3des_ede_cbc_sha": {"type": "cbc", "key": 24, "block": 8, "mac": 20, "hash": hashlib.sha256, "impl": TripleDES},
    "rc4_128_sha": {"type": "stream", "key": 16, "block": 0, "mac": 20, "hash": hashlib.sha256, "impl": ARC4},
}

SUITE_IDS = {
    ("1.3", "aes_128_gcm"): 0x1301, ("1.3", "aes_256_gcm"): 0x1302, ("1.3", "chacha20_poly1305"): 0x1303,
    ("rsa", "aes_128_cbc_sha"): 0x002F, ("rsa", "3des_ede_cbc_sha"): 0x000A, ("rsa", "rc4_128_sha"): 0x0005,
    ("rsa", "aes_128_gcm"): 0x009C, ("rsa", "aes_256_gcm"): 0x009D,
    ("ecdhe_rsa", "aes_128_cbc_sha"): 0xC013, ("ecdhe_rsa", "3des_ede_cbc_sha"): 0xC012, ("ecdhe_rsa", "rc4_128_sha"): 0xC011,
    ("ecdhe_rsa", "aes_128_gcm"): 0xC02F, ("ecdhe_rsa", "aes_256_gcm"): 0xC030, ("ecdhe_rsa", "chacha20_poly1305"): 0xCCA8,
    ("ecdhe_ecdsa", "aes_128_cbc_sha"): 0xC009, ("ecdhe_ecdsa", "3des_ede_cbc_sha"): 0xC008, ("ecdhe_ecdsa", "rc4_128_sha"): 0xC007,
    ("ecdhe_ecdsa", "aes_128_gcm"): 0xC02B, ("ecdhe_ecdsa", "aes_256_gcm"): 0xC02C, ("ecdhe_ecdsa", "chacha20_poly1305"): 0xCCA9,
}


class RecordLayer:
    def __init__(self, version, suite, key, iv, mac_key=b""):
        self.v, self.s, self.key, self.iv, self.mac_key = version, SUITES[suite], key, iv, mac_key
        self.seq = 0
        self.last_block = iv
        self.stream = None
        if self.s["type"] == "stream":
            c = Cipher(self.s["impl"](key), mode=None)
            self.stream = (c.encryptor(), c.decryptor())
        self.trace = []

    def _vcode(self):
        return {"1.0": 0x0301, "1.1": 0x0302, "1.2": 0x0303, "1.3": 0x0303}[self.v]

    def _mac(self, ctype, data):
        return hmac.new(self.mac_key, struct.pack(">Q", self.seq) + u8(ctype) + u16(self._vcode()) + v16(data), hashlib.sha1).digest()

    def encrypt(self, data, ctype=23, explicit_iv=None):
        t = self.s["type"]
        if t == "aead" and self.v == "1.3":
            nonce = bytes(a ^ b for a, b in zip(self.iv, struct.pack(">Q", self.seq).rjust(12, b"\x00")))
            inner = data + u8(ctype)
            hdr = u8(23) + u16(0x0303) + u16(len(inner) + 16)
            ct = self.s["impl"](self.key).encrypt(nonce, inner, hdr)
            rec = hdr + ct
        elif t == "aead":
            explicit = struct.pack(">Q", self.seq)
            nonce = self.iv[:4] + explicit if self.s["impl"] is AESGCM else bytes(a ^ b for a, b in zip(self.iv, struct.pack(">Q", self.seq).rjust(12, b"\x00")))
            aad = struct.pack(">Q", self.seq) + u8(ctype) + u16(self._vcode()) + u16(len(data))
            ct = self.s["impl"](self.key).encrypt(nonce, data, aad)
            body = (explicit if self.s["impl"] is AESGCM else b"") + ct
            rec = u8(ctype) + u16(self._vcode()) + v16(body)
        elif t == "cbc":
            bs = self.s["block"]
            mac = self._mac(ctype, data)
            pt = data + mac
            padlen = bs - (len(pt) + 1) % bs
            pt += bytes([padlen]) * (padlen + 1)
            if self.v == "1.0":
                iv = self.last_block
                prefix = b""
            else:
                iv = explicit_iv or __import__("os").urandom(bs)
                prefix = iv
            enc = Cipher(self.s["impl"](self.key), modes.CBC(iv)).encryptor()
            ct = enc.update(pt) + enc.finalize()
            self.trace.append({"seq": self.seq, "iv": iv.hex(), "last_block": ct[-bs:].hex()})
            self.last_block = ct[-bs:]
            rec = u8(ctype) + u16(self._vcode()) + v16(prefix + ct)
        else:
            mac = self._mac(ctype, data)
            ct = self.stream[0].update(data + mac)
            rec = u8(ctype) + u16(self._vcode()) + v16(ct)
        self.seq += 1
        return rec

    def decrypt(self, rec):
        t = self.s["type"]
        body = rec[5:]
        ctype = rec[0]
        if t == "aead" and self.v == "1.3":
            nonce = bytes(a ^ b for a, b in zip(self.iv, struct.pack(">Q", self.seq).rjust(12, b"\x00")))
            inner = self.s["impl"](self.key).decrypt(nonce, body, rec[:5])
            self.seq += 1
            return inner[:-1]
        if t == "aead":
            if self.s["impl"] is AESGCM:
                explicit, ct = body[:8], body[8:]
                nonce = self.iv[:4] + explicit
            else:
                ct = body
                nonce = bytes(a ^ b for a, b in zip(self.iv, struct.pack(">Q", self.seq).rjust(12, b"\x00")))
            aad = struct.pack(">Q", self.seq) + u8(ctype) + u16(self._vcode()) + u16(len(ct) - 16)
            out = self.s["impl"](self.key).decrypt(nonce, ct, aad)
            self.seq += 1
            return out
        if t == "cbc":
            bs = self.s["block"]
            if self.v == "1.0":
                iv, ct = self.last_block, body
            else:
                iv, ct = body[:bs], body[bs:]
            dec = Cipher(self.s["impl"](self.key), modes.CBC(iv)).decryptor()
            pt = dec.update(ct) + dec.finalize()
            self.last_block = ct[-bs:]
            pt = pt[: -(pt[-1] + 1)]
            data, mac = pt[:-20], pt[-20:]
            if not hmac.compare_digest(mac, self._mac(ctype, data)):
                raise ValueError("bad_record_mac")
            self.seq += 1
            return data
        pt = self.stream[1].update(body)
        data, mac = pt[:-20], pt[-20:]
        if not hmac.compare_digest(mac, self._mac(ctype, data)):
            raise ValueError("bad_record_mac")
        self.seq += 1
        return data
