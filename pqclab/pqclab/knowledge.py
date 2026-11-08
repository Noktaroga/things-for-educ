STAGES = [
    {"id": "negociacion", "n": 1, "nombre": "Negociacion", "campos": ["version", "server_min_version", "client_min_version", "fallback_scsv"],
     "que_pasa": "Cliente y servidor acuerdan version de TLS y algoritmos. Es el primer mensaje: ClientHello.",
     "por_que": "Si un atacante logra que acuerden algo viejo, todo lo demas se debilita."},
    {"id": "kex", "n": 2, "nombre": "Intercambio de claves", "campos": ["kex"],
     "que_pasa": "Ambos lados calculan el mismo secreto sin enviarlo por la red.",
     "por_que": "De este secreto salen TODAS las claves de cifrado. Si se rompe, se lee todo el trafico."},
    {"id": "auth", "n": 3, "nombre": "Autenticacion", "campos": ["sig", "ca_sig", "verify_cert", "mtls"],
     "que_pasa": "El servidor prueba quien es con un certificado firmado por una CA y una firma sobre el handshake.",
     "por_que": "Sin autenticacion, un intermediario podria hacerse pasar por el banco."},
    {"id": "kdf", "n": 4, "nombre": "Derivacion de claves", "campos": ["version"],
     "que_pasa": "El secreto compartido se expande en claves de cifrado, IVs y claves de integridad.",
     "por_que": "Cada direccion y cada fase usa claves distintas; asi un fallo no contamina el resto."},
    {"id": "registro", "n": 5, "nombre": "Cifrado de registros", "campos": ["suite", "constant_time_rsa"],
     "que_pasa": "Cada mensaje de la aplicacion se cifra y se protege contra modificaciones.",
     "por_que": "Es lo que realmente protege los datos: contrasenas, transferencias, tokens."},
    {"id": "extras", "n": 6, "nombre": "Funciones extra", "campos": ["early_data", "anti_replay"],
     "que_pasa": "Optimizaciones como 0-RTT para enviar datos antes de terminar el handshake.",
     "por_que": "Ganan velocidad pero abren riesgos nuevos si no se controlan."},
]

FIELDS = {
    "version": {"nombre": "Version TLS", "etapa": "negociacion", "que_es": "La version del protocolo que se usara en la conexion."},
    "kex": {"nombre": "Intercambio de claves (KEX)", "etapa": "kex", "que_es": "El algoritmo con el que cliente y servidor crean un secreto comun."},
    "sig": {"nombre": "Firma del servidor", "etapa": "auth", "que_es": "Algoritmo de la clave del certificado del servidor. Firma el handshake para probar identidad."},
    "ca_sig": {"nombre": "Firma de la CA", "etapa": "auth", "que_es": "Algoritmo con que la Autoridad Certificadora firma los certificados de la cadena."},
    "suite": {"nombre": "Cifrado de registros", "etapa": "registro", "que_es": "Algoritmo simetrico que cifra los datos de la aplicacion."},
    "server_min_version": {"nombre": "Version minima del servidor", "etapa": "negociacion", "que_es": "La version mas vieja que el servidor acepta."},
    "client_min_version": {"nombre": "Version minima del cliente", "etapa": "negociacion", "que_es": "La version mas vieja que el cliente esta dispuesto a usar."},
    "fallback_scsv": {"nombre": "TLS_FALLBACK_SCSV", "etapa": "negociacion", "que_es": "Senal que el cliente agrega cuando reintenta con una version menor, para que el servidor detecte un downgrade forzado.", "aporta": "Bloquea ataques de downgrade en TLS 1.0-1.2.", "mundo_real": "Se agrego tras POODLE (2014). Navegadores y servidores modernos lo soportan."},
    "verify_cert": {"nombre": "Verificar certificado", "etapa": "auth", "que_es": "El cliente valida la cadena de certificados contra una raiz confiable.", "aporta": "Sin esto cualquiera con un certificado falso puede interceptar.", "mundo_real": "Desactivarlo (verify=False en codigo) es uno de los errores mas comunes en integraciones internas."},
    "mtls": {"nombre": "mTLS (TLS mutuo)", "etapa": "auth", "que_es": "El cliente tambien presenta un certificado.", "aporta": "Ambos extremos quedan autenticados, no solo el servidor.", "mundo_real": "Microservicios, APIs bancarias entre empresas (open banking), conexion a HSMs."},
    "early_data": {"nombre": "0-RTT (early data)", "etapa": "extras", "que_es": "El cliente envia datos en el primer mensaje usando una clave de una sesion anterior.", "aporta": "Ahorra un viaje de ida y vuelta: la primera peticion llega antes.", "mundo_real": "CDNs como Cloudflare lo usan para GET idempotentes; los bancos suelen desactivarlo."},
    "anti_replay": {"nombre": "Anti-replay", "etapa": "extras", "que_es": "El servidor recuerda los mensajes 0-RTT ya vistos y rechaza repeticiones.", "aporta": "Evita que un atacante reenvie la misma peticion 0-RTT.", "mundo_real": "Sin esto, una transferencia enviada en 0-RTT podria ejecutarse dos veces."},
    "constant_time_rsa": {"nombre": "Descifrado RSA en tiempo constante", "etapa": "registro", "que_es": "El servidor responde igual ante un relleno RSA valido o invalido.", "aporta": "Elimina el oraculo que usa el ataque Bleichenbacher/ROBOT.", "mundo_real": "ROBOT (2017) afecto a F5, Citrix, Cisco por no hacer esto bien."},
}

OPTIONS = {
    "version": {
        "1.0": {"que_hace": "Version de 1999. Handshake de 2 viajes, IV predecible en CBC, PRF con MD5+SHA1.", "aporta": "Solo compatibilidad con sistemas muy antiguos.", "clasico": "roto", "cuantico": "roto", "mundo_real": "Prohibida por RFC 8996 (2021) y por PCI DSS. Navegadores la eliminaron en 2020.", "riesgo": "BEAST, POODLE-TLS, sin AEAD."},
        "1.1": {"que_hace": "Corrige el IV predecible de 1.0 con IV explicito. Sigue sin AEAD ni SHA-256.", "aporta": "Algo mas seguro que 1.0, pero obsoleta.", "clasico": "debil", "cuantico": "roto", "mundo_real": "Tambien prohibida por RFC 8996.", "riesgo": "Sin cifrado autenticado moderno."},
        "1.2": {"que_hace": "Agrega AEAD (GCM/ChaCha20), SHA-256 y negociacion de firmas. Handshake de 2 viajes.", "aporta": "Base segura aun aceptada si se configura bien.", "clasico": "ok", "cuantico": "roto", "mundo_real": "Todavia muy usada en bancos y APIs internas. No soporta intercambio post-cuantico estandar.", "riesgo": "Configuraciones debiles posibles (RSA kex, CBC, RC4)."},
        "1.3": {"que_hace": "Handshake de 1 viaje, todo cifrado tras ServerHello, solo AEAD, siempre PFS.", "aporta": "Elimina por diseno las opciones inseguras y permite KEX post-cuantico.", "clasico": "ok", "cuantico": "depende del KEX", "mundo_real": "Por defecto en navegadores y CDNs. Unica version con ML-KEM estandarizado.", "riesgo": "0-RTT mal usado."},
    },
    "kex": {
        "rsa": {"que_hace": "El cliente inventa el secreto y lo cifra con la clave RSA del certificado.", "aporta": "Nada moderno: sin secreto efimero.", "clasico": "debil", "cuantico": "roto", "mundo_real": "Eliminado en TLS 1.3. Si alguien roba la clave del servidor, descifra todo lo grabado (sin PFS).", "riesgo": "Sin PFS, Bleichenbacher/ROBOT, HNDL."},
        "x25519": {"que_hace": "Diffie-Hellman efimero sobre la curva 25519.", "aporta": "Secreto nuevo por conexion (PFS). Rapido: 32 bytes por lado.", "clasico": "ok", "cuantico": "roto", "mundo_real": "El intercambio mas usado en internet hoy.", "riesgo": "HNDL: un computador cuantico futuro resuelve el logaritmo discreto."},
        "secp256r1": {"que_hace": "Diffie-Hellman efimero sobre la curva NIST P-256.", "aporta": "PFS con curva aprobada por NIST/FIPS.", "clasico": "ok", "cuantico": "roto", "mundo_real": "Comun en entornos regulados y HSMs.", "riesgo": "HNDL."},
        "secp384r1": {"que_hace": "Diffie-Hellman efimero sobre P-384.", "aporta": "Mas margen clasico que P-256.", "clasico": "ok", "cuantico": "roto", "mundo_real": "Exigido por CNSA 1.0 en gobierno de EE.UU.", "riesgo": "HNDL."},
        "mlkem512": {"que_hace": "KEM post-cuantico ML-KEM (FIPS 203), nivel 1.", "aporta": "Resistencia cuantica con claves de ~800 bytes.", "clasico": "ok", "cuantico": "ok", "mundo_real": "Poco desplegado; se prefiere 768.", "riesgo": "Sin respaldo clasico si ML-KEM tuviera un fallo."},
        "mlkem768": {"que_hace": "ML-KEM nivel 3, solo post-cuantico.", "aporta": "Resistencia cuantica, ~1.2 KB por lado.", "clasico": "ok", "cuantico": "ok", "mundo_real": "Disponible en OpenSSL 3.5+, poco usado solo.", "riesgo": "Sin respaldo clasico."},
        "mlkem1024": {"que_hace": "ML-KEM nivel 5, solo post-cuantico.", "aporta": "Maximo margen cuantico.", "clasico": "ok", "cuantico": "ok", "mundo_real": "Exigido por CNSA 2.0 para sistemas de seguridad nacional.", "riesgo": "Mas bytes y menos compatibilidad."},
        "x25519mlkem768": {"que_hace": "Hibrido: ML-KEM-768 + X25519. El secreto se rompe solo si se rompen ambos.", "aporta": "Protege contra HNDL sin depender solo de un algoritmo nuevo.", "clasico": "ok", "cuantico": "ok", "mundo_real": "Por defecto en Chrome, Firefox, Edge, Cloudflare desde 2024-2025.", "riesgo": "ClientHello mas grande (~1.2 KB extra)."},
        "secp256r1mlkem768": {"que_hace": "Hibrido P-256 + ML-KEM-768.", "aporta": "Igual que el anterior pero con curva aprobada por FIPS.", "clasico": "ok", "cuantico": "ok", "mundo_real": "Pensado para entornos que exigen curvas NIST.", "riesgo": "Menos soporte que x25519mlkem768."},
        "secp384r1mlkem1024": {"que_hace": "Hibrido P-384 + ML-KEM-1024.", "aporta": "Maximo margen clasico y cuantico.", "clasico": "ok", "cuantico": "ok", "mundo_real": "Orientado a CNSA 2.0.", "riesgo": "El mas pesado de los hibridos."},
    },
    "sig": {
        "rsa_pkcs1_2048": {"que_hace": "Firma RSA con relleno PKCS#1 v1.5.", "aporta": "Maxima compatibilidad con clientes viejos.", "clasico": "ok", "cuantico": "roto", "mundo_real": "Aun en muchos certificados corporativos. TLS 1.3 no la permite en CertificateVerify.", "riesgo": "Suplantacion post-cuantica."},
        "rsa_pss_2048": {"que_hace": "Firma RSA con relleno PSS (probabilistico).", "aporta": "RSA con prueba de seguridad moderna.", "clasico": "ok", "cuantico": "roto", "mundo_real": "Obligatoria para RSA en TLS 1.3.", "riesgo": "Suplantacion post-cuantica."},
        "rsa_pss_3072": {"que_hace": "RSA-PSS de 3072 bits.", "aporta": "Mas margen clasico.", "clasico": "ok", "cuantico": "roto", "mundo_real": "Recomendado por NIST para uso despues de 2030 en clasico.", "riesgo": "Suplantacion post-cuantica; firmas mas lentas."},
        "ecdsa_p256": {"que_hace": "Firma de curva eliptica P-256.", "aporta": "Firmas pequenas (~70 bytes) y rapidas.", "clasico": "ok", "cuantico": "roto", "mundo_real": "La mayoria de certificados de Let's Encrypt y CDNs.", "riesgo": "Suplantacion post-cuantica."},
        "ed25519": {"que_hace": "Firma EdDSA sobre la curva 25519.", "aporta": "Rapida, determinista, dificil de implementar mal.", "clasico": "ok", "cuantico": "roto", "mundo_real": "SSH, firmas internas. Pocas CAs publicas la emiten.", "riesgo": "Suplantacion post-cuantica; poca compatibilidad."},
        "mldsa44": {"que_hace": "Firma post-cuantica ML-DSA (FIPS 204), nivel 2.", "aporta": "Resistencia cuantica en autenticacion.", "clasico": "ok", "cuantico": "ok", "mundo_real": "Ninguna CA publica la emite aun; se prueba en PKI privadas.", "riesgo": "Firmas de ~2.4 KB, cadenas grandes."},
        "mldsa65": {"que_hace": "ML-DSA nivel 3.", "aporta": "Resistencia cuantica con margen medio.", "clasico": "ok", "cuantico": "ok", "mundo_real": "Candidato principal para PKI post-cuantica.", "riesgo": "Firma ~3.3 KB, clave ~2 KB."},
        "mldsa87": {"que_hace": "ML-DSA nivel 5.", "aporta": "Maximo margen cuantico.", "clasico": "ok", "cuantico": "ok", "mundo_real": "CNSA 2.0.", "riesgo": "Firma ~4.6 KB."},
        "ecdsa_p256_mldsa65": {"que_hace": "Firma compuesta: ECDSA y ML-DSA a la vez; ambas deben validar.", "aporta": "Seguridad si cualquiera de las dos resiste.", "clasico": "ok", "cuantico": "ok", "mundo_real": "Borrador IETF de certificados compuestos para la transicion.", "riesgo": "Lo mas pesado en bytes."},
    },
    "suite": {
        "aes_128_gcm": {"que_hace": "AES-128 en modo GCM: cifra y autentica en una sola operacion.", "aporta": "Rapido con aceleracion de hardware (AES-NI).", "clasico": "ok", "cuantico": "ok", "mundo_real": "La suite mas usada en internet.", "riesgo": "Grover reduce a ~64 bits de seguridad cuantica: aceptable hoy."},
        "aes_256_gcm": {"que_hace": "AES-256-GCM.", "aporta": "Margen completo frente a Grover (128 bits cuanticos).", "clasico": "ok", "cuantico": "ok", "mundo_real": "Exigido por CNSA 2.0.", "riesgo": "Algo mas lento."},
        "chacha20_poly1305": {"que_hace": "Cifrado de flujo ChaCha20 con autenticador Poly1305.", "aporta": "Rapido en moviles sin AES por hardware.", "clasico": "ok", "cuantico": "ok", "mundo_real": "Preferido por Android y Chrome en ARM antiguos.", "riesgo": "Ninguno conocido."},
        "aes_128_cbc_sha": {"que_hace": "AES-CBC con HMAC-SHA1 (MAC y luego cifrar).", "aporta": "Compatibilidad con TLS 1.0-1.2.", "clasico": "debil", "cuantico": "debil", "mundo_real": "Origen de BEAST, Lucky13 y POODLE.", "riesgo": "Oraculos de relleno."},
        "3des_ede_cbc_sha": {"que_hace": "Triple DES con bloques de 64 bits.", "aporta": "Solo compatibilidad muy antigua.", "clasico": "roto", "cuantico": "roto", "mundo_real": "Retirado por NIST en 2023.", "riesgo": "SWEET32: colisiones tras ~32 GB."},
        "rc4_128_sha": {"que_hace": "Cifrado de flujo RC4.", "aporta": "Nada.", "clasico": "roto", "cuantico": "roto", "mundo_real": "Prohibido por RFC 7465 (2015).", "riesgo": "Sesgos estadisticos que revelan texto plano."},
    },
}

OPTIONS["ca_sig"] = {k: dict(v, que_hace="La CA firma los certificados con: " + v["que_hace"][0].lower() + v["que_hace"][1:], aporta="Protege la cadena de confianza: " + v["aporta"][0].lower() + v["aporta"][1:]) for k, v in OPTIONS["sig"].items()}

for _f in ("server_min_version", "client_min_version"):
    OPTIONS[_f] = {v: {"que_hace": f"Acepta conexiones desde TLS {v} hacia arriba.", "aporta": "Mientras mas alta, menos superficie de downgrade." if v in ("1.2", "1.3") else "Abre la puerta a versiones obsoletas.", "clasico": "ok" if v in ("1.2", "1.3") else "debil", "cuantico": "-", "mundo_real": "PCI DSS exige minimo TLS 1.2." , "riesgo": "Clientes antiguos quedan fuera." if v == "1.3" else ("Downgrade a versiones rotas." if v in ("1.0", "1.1") else "")} for v in ("1.0", "1.1", "1.2", "1.3")}

for _f in ("fallback_scsv", "verify_cert", "mtls", "early_data", "anti_replay", "constant_time_rsa"):
    _d = FIELDS[_f]
    OPTIONS[_f] = {
        True: {"que_hace": "Activado. " + _d["que_es"], "aporta": _d["aporta"], "mundo_real": _d["mundo_real"]},
        False: {"que_hace": "Desactivado.", "aporta": "Se pierde: " + _d["aporta"][0].lower() + _d["aporta"][1:], "mundo_real": _d["mundo_real"]},
    }


def ficha(field, value):
    o = OPTIONS.get(field, {}).get(value, {})
    f = FIELDS.get(field, {})
    st = next((s for s in STAGES if s["id"] == f.get("etapa")), None)
    return {"campo": field, "valor": value, "campo_nombre": f.get("nombre", field), "campo_que_es": f.get("que_es", ""), "etapa": st and {"id": st["id"], "n": st["n"], "nombre": st["nombre"], "que_pasa": st["que_pasa"]}, **o}


def all_knowledge():
    from . import learning
    return {"stages": STAGES, "fields": FIELDS, "options": {f: {str(k).lower() if isinstance(k, bool) else k: v for k, v in d.items()} for f, d in OPTIONS.items()}, **learning.all_extra()}
