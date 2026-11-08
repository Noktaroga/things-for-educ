"""Contenido didactico: fichas de ataques, glosario y 'donde se configura'.

Es solo datos. Los tests verifican que cada mitigacion realmente detenga su ataque.
"""

ATAQUES = {
    "hndl": {
        "nombre": "HNDL: capturar hoy, descifrar mañana",
        "que_es": "Un adversario graba hoy tráfico cifrado que no puede leer y lo guarda hasta tener un computador cuántico capaz de romper el intercambio de claves (algoritmo de Shor).",
        "pasos": [
            "El atacante graba el handshake y los datos cifrados en la red (no necesita romper nada todavía).",
            "El secreto de la sesión salió de x25519 / ECDHE / RSA: un problema que Shor resuelve en tiempo polinomial.",
            "Años después, un computador cuántico recupera el secreto compartido a partir de las claves públicas grabadas.",
            "Con el secreto deriva las claves de sesión y lee todo lo grabado: contraseñas, tokens, transferencias.",
        ],
        "caso": {"nombre": "NSM-10 (EE.UU., 2022)", "texto": "El memorando presidencial ordena migrar a criptografía post-cuántica precisamente porque la captura de tráfico es posible hoy, aunque el computador cuántico no exista aún."},
        "causa": [["kex", ["rsa", "x25519", "secp256r1", "secp384r1"]]],
        "mitigacion": {"version": "1.3", "kex": "x25519mlkem768"},
        "mitigacion_txt": "Intercambio híbrido x25519 + ML-KEM-768 en TLS 1.3: el secreto necesita romper AMBOS componentes.",
    },
    "key_compromise": {
        "nombre": "Robo de la clave privada del servidor",
        "que_es": "Si el secreto de sesión depende de la clave del certificado (RSA), quien la robe en el futuro descifra todas las sesiones grabadas en el pasado.",
        "pasos": [
            "El atacante graba tráfico durante meses.",
            "Con RSA, el cliente cifró el secreto con la clave pública del certificado.",
            "El atacante obtiene la clave privada (intrusión, insider, bug de memoria).",
            "Descifra el secreto de cada sesión grabada y lee el tráfico antiguo.",
        ],
        "caso": {"nombre": "Heartbleed (2014)", "texto": "Un bug de OpenSSL permitía leer la memoria del servidor, incluida la clave privada. Los sitios sin PFS tenían expuesto todo su tráfico histórico."},
        "causa": [["kex", ["rsa"]]],
        "mitigacion": {"version": "1.2", "kex": "x25519"},
        "mitigacion_txt": "Claves efímeras (ECDHE o ML-KEM): cada conexión usa un secreto nuevo que no depende de la clave del certificado. Eso es PFS.",
    },
    "downgrade": {
        "nombre": "Downgrade de versión",
        "que_es": "Un intermediario hace fallar conexiones modernas para que cliente y servidor 'reintenten' con una versión más vieja y débil.",
        "pasos": [
            "El atacante interfiere el intento TLS moderno (corta o altera paquetes).",
            "El cliente, para ser compatible, reintenta con una versión menor.",
            "Si el servidor la acepta y no hay señal de fallback, la conexión se establece con la versión débil.",
            "El atacante explota las debilidades de esa versión (POODLE, BEAST...).",
        ],
        "caso": {"nombre": "POODLE (2014)", "texto": "Forzaba el downgrade a SSL 3.0 y descifraba cookies byte a byte. La respuesta fue TLS_FALLBACK_SCSV y eliminar SSL 3.0."},
        "causa": [["server_min_version", ["1.0", "1.1"]], ["fallback_scsv", [False]]],
        "mitigacion": {"server_min_version": "1.2", "client_min_version": "1.2", "fallback_scsv": True},
        "mitigacion_txt": "Subir la versión mínima a 1.2 y activar TLS_FALLBACK_SCSV. En TLS 1.3 además existe el centinela DOWNGRD.",
    },
    "beast": {
        "nombre": "BEAST: IV predecible en CBC",
        "que_es": "En TLS 1.0 con CBC, el IV del siguiente registro es el último bloque cifrado del anterior: el atacante puede predecirlo y adivinar el texto.",
        "pasos": [
            "El atacante inyecta texto en la conexión (por ejemplo con JavaScript en el navegador).",
            "Como el IV es predecible, arma un bloque que prueba una hipótesis sobre un byte secreto.",
            "Si el bloque cifrado coincide, la hipótesis era correcta.",
            "Repite byte a byte hasta recuperar la cookie de sesión.",
        ],
        "caso": {"nombre": "BEAST (2011)", "texto": "Duong y Rizzo recuperaron cookies de sesión de HTTPS en minutos. Obligó a migrar a TLS 1.1+ y a preferir cifrados AEAD."},
        "causa": [["version", ["1.0"]], ["suite", ["aes_128_cbc_sha"]]],
        "mitigacion": {"version": "1.2", "suite": "aes_128_gcm"},
        "mitigacion_txt": "TLS 1.1 o superior (IV explícito) y, mejor, cifrado AEAD como AES-GCM.",
    },
    "sweet32": {
        "nombre": "SWEET32: cifrados de bloque de 64 bits",
        "que_es": "3DES cifra en bloques de 64 bits. Por la paradoja del cumpleaños, tras ~32 GB con la misma clave aparecen colisiones que filtran texto.",
        "pasos": [
            "El atacante fuerza una sesión larga y persistente con 3DES.",
            "Genera muchas peticiones idénticas con la cookie secreta.",
            "Tras ~2³² bloques, dos bloques cifrados coinciden (cumpleaños).",
            "XOR de los textos revela información de la cookie.",
        ],
        "caso": {"nombre": "SWEET32 (2016)", "texto": "Bhargavan y Leurent lo demostraron contra HTTPS y OpenVPN. 3DES quedó deprecado por NIST."},
        "causa": [["suite", ["3des_ede_cbc_sha"]]],
        "mitigacion": {"suite": "aes_128_gcm"},
        "mitigacion_txt": "Usar AES (bloque de 128 bits) con GCM, o ChaCha20-Poly1305.",
    },
    "rc4_bias": {
        "nombre": "Sesgos estadísticos de RC4",
        "que_es": "RC4 genera un flujo de bytes con sesgos: ciertos valores aparecen más de lo esperado. Con millones de cifrados del mismo texto se recupera el secreto.",
        "pasos": [
            "El atacante hace que el navegador repita la misma petición con la cookie.",
            "Captura millones de cifrados de esa misma cookie con claves distintas.",
            "Cuenta qué valor aparece más en cada posición.",
            "El sesgo delata el byte real de la cookie.",
        ],
        "caso": {"nombre": "RC4 NOMORE (2015)", "texto": "Recuperó una cookie en ~75 horas. RFC 7465 prohibió RC4 en TLS."},
        "causa": [["suite", ["rc4_128_sha"]]],
        "mitigacion": {"suite": "aes_128_gcm"},
        "mitigacion_txt": "Eliminar RC4 de la lista de suites.",
    },
    "bleichenbacher": {
        "nombre": "Oráculo de Bleichenbacher (ROBOT)",
        "que_es": "Si el servidor responde distinto según el relleno PKCS#1 del secreto RSA sea válido o no, el atacante usa esas respuestas como oráculo para descifrar.",
        "pasos": [
            "El atacante toma un secreto RSA cifrado que grabó.",
            "Lo multiplica por valores conocidos y lo envía al servidor muchas veces.",
            "Cada respuesta (alerta de padding o continuar) revela si el resultado empieza con 00 02.",
            "Miles de consultas después, reconstruye el secreto y descifra la sesión.",
        ],
        "caso": {"nombre": "ROBOT (2017)", "texto": "Variante del ataque de 1998 que seguía funcionando en F5, Citrix y otros equipos 19 años después."},
        "causa": [["kex", ["rsa"]], ["constant_time_rsa", [False]]],
        "mitigacion": {"version": "1.2", "kex": "x25519", "constant_time_rsa": True},
        "mitigacion_txt": "Eliminar el transporte de claves RSA. Si no se puede, tratamiento de errores en tiempo constante (RFC 5246 §7.4.7.1).",
    },
    "replay_0rtt": {
        "nombre": "Repetición de 0-RTT",
        "que_es": "Los datos 0-RTT viajan antes de que el servidor haya contribuido al handshake, así que un atacante puede reenviarlos y el servidor los procesa dos veces.",
        "pasos": [
            "El cliente envía una petición dentro del ClientHello (0-RTT).",
            "El atacante copia ese paquete.",
            "Lo reenvía al servidor, que lo acepta como una conexión nueva.",
            "La acción se ejecuta dos veces (por ejemplo, una transferencia).",
        ],
        "caso": {"nombre": "RFC 8446 §8", "texto": "El estándar advierte que 0-RTT no tiene protección de repetición por diseño. Los CDN suelen aceptarlo solo en peticiones idempotentes (GET)."},
        "causa": [["early_data", [True]], ["anti_replay", [False]]],
        "mitigacion": {"anti_replay": True},
        "mitigacion_txt": "Activar anti-replay (caché de tickets) o aceptar 0-RTT solo en operaciones idempotentes.",
    },
    "cert_tamper": {
        "nombre": "Certificado alterado o falso",
        "que_es": "Si el cliente no valida la cadena de certificados, cualquiera puede presentarse como el banco con un certificado manipulado.",
        "pasos": [
            "El atacante se interpone entre cliente y servidor.",
            "Presenta un certificado modificado o emitido por una CA no confiable.",
            "Un cliente con verificación desactivada lo acepta.",
            "El atacante descifra y reenvía el tráfico (man-in-the-middle).",
        ],
        "caso": {"nombre": "DigiNotar (2011)", "texto": "Una CA comprometida emitió certificados falsos de google.com usados para espiar a usuarios en Irán. DigiNotar fue retirada de los navegadores."},
        "causa": [["verify_cert", [False]]],
        "mitigacion": {"verify_cert": True},
        "mitigacion_txt": "Verificar siempre la cadena, el nombre y la revocación. Nunca desactivar la validación en producción.",
    },
    "quantum_impersonation": {
        "nombre": "Suplantación con firmas rotas por Shor",
        "que_es": "Un computador cuántico podría calcular la clave privada de un certificado ECDSA/RSA y firmar como el servidor. A diferencia de HNDL, es un ataque activo y no retroactivo.",
        "pasos": [
            "El atacante tiene un computador cuántico (CRQC) y la clave pública del certificado.",
            "Con Shor calcula la clave privada.",
            "Se presenta como el servidor con firmas válidas.",
            "El cliente confía y cae en un man-in-the-middle.",
        ],
        "caso": {"nombre": "FIPS 204 (2024)", "texto": "NIST estandarizó ML-DSA como firma post-cuántica. Aún no existe un ataque real: depende de hardware cuántico que hoy no existe."},
        "causa": [["sig", ["ecdsa_p256", "rsa_pss_2048", "rsa_pss_3072", "rsa_pkcs1_2048", "ed25519"]]],
        "mitigacion": {"sig": "ecdsa_p256_mldsa65", "ca_sig": "ecdsa_p256_mldsa65"},
        "mitigacion_txt": "Firma compuesta ECDSA + ML-DSA-65 en hoja y CA: sigue siendo válida si cualquiera de los dos resiste. Costo: la cadena crece y pasa a ser vulnerable a «amplificación» (ver esa ficha): no existe mitigación gratis.",
    },
    "amplification": {
        "nombre": "Amplificación (QUIC / UDP)",
        "que_es": "En protocolos sobre UDP el servidor no debe responder mucho más de lo que recibió antes de validar al cliente (límite 3×). Certificados post-cuánticos grandes lo superan.",
        "pasos": [
            "El atacante suplanta la IP de la víctima y envía un ClientHello pequeño.",
            "El servidor responde con un primer vuelo enorme (cadena de certificados).",
            "La respuesta llega a la víctima, no al atacante.",
            "El tráfico se amplifica varias veces: es un DoS reflejado.",
        ],
        "caso": {"nombre": "RFC 9000 §8.1", "texto": "QUIC impone un límite de 3× antes de validar la dirección del cliente. Las firmas ML-DSA de 2–4 KB por certificado hacen fácil excederlo."},
        "causa": [["sig", ["mldsa44", "mldsa65", "mldsa87", "ecdsa_p256_mldsa65"]]],
        "mitigacion": {"sig": "ecdsa_p256", "ca_sig": "ecdsa_p256"},
        "mitigacion_txt": "Compresión de certificados (RFC 8879), cadenas cortas, o diseños como KEMTLS. Ojo: bajar a ECDSA elimina el riesgo pero pierde protección contra suplantación cuántica.",
    },
    "middlebox_fragmentation": {
        "nombre": "ClientHello grande rompe middleboxes",
        "que_es": "Con ML-KEM-1024 el ClientHello (≈1700 B) supera un paquete (≈1460 B); con ML-KEM-768 híbrido (≈1350 B) todavía cabe. Firewalls y balanceadores antiguos que esperan un ClientHello en un solo segmento pueden cortar la conexión.",
        "pasos": [
            "El cliente envía un ClientHello con una clave pública ML-KEM de más de 1 KB.",
            "El mensaje se parte en 2 segmentos TCP.",
            "El middlebox solo inspecciona el primero y no entiende el mensaje.",
            "Descarta la conexión: el usuario ve un fallo intermitente.",
        ],
        "caso": {"nombre": "Chrome y Kyber (2024)", "texto": "Al activar el intercambio híbrido con ML-KEM, algunos firewalls y balanceadores empezaron a cortar conexiones por no reensamblar ClientHellos fragmentados."},
        "causa": [["kex", ["secp384r1mlkem1024", "mlkem1024"]]],
        "mitigacion": {"kex": "x25519mlkem768"},
        "mitigacion_txt": "ML-KEM-768 híbrido (≈1350 B) cabe en un solo paquete y conserva la protección post-cuántica. ML-KEM-1024 (≈1700 B) ya lo supera: usarlo solo tras probar los middleboxes.",
    },
}

GLOSARIO = {
    "PFS": "Perfect Forward Secrecy: cada sesión usa claves efímeras; robar la clave del servidor no abre sesiones pasadas.",
    "AEAD": "Cifrado autenticado con datos asociados (AES-GCM, ChaCha20-Poly1305): cifra y detecta modificaciones en una sola operación.",
    "HKDF": "HMAC-based Key Derivation Function: expande un secreto en varias claves independientes. TLS 1.3 la usa en todo el calendario de claves.",
    "KEM": "Key Encapsulation Mechanism: uno genera un secreto y lo encapsula con la clave pública del otro. ML-KEM es el KEM post-cuántico estándar.",
    "KEX": "Key Exchange: la forma en que cliente y servidor acuerdan un secreto compartido.",
    "CA": "Autoridad Certificadora: entidad de confianza que firma certificados para garantizar a quién pertenece una clave pública.",
    "RTT": "Round-Trip Time: un viaje de ida y vuelta por la red. Menos RTT en el handshake = conexión más rápida.",
    "HNDL": "Harvest Now, Decrypt Later: grabar tráfico hoy para descifrarlo cuando exista un computador cuántico.",
    "JA3": "Huella MD5 del ClientHello (versiones, suites, extensiones) que identifica la herramienta del cliente.",
    "JA4": "Sucesor de JA3: huella legible y más estable del ClientHello, resistente al orden aleatorio de extensiones.",
    "mTLS": "TLS mutuo: además del servidor, el cliente también presenta un certificado.",
    "ML-KEM": "Module-Lattice KEM (FIPS 203, antes Kyber): intercambio de claves post-cuántico basado en retículos.",
    "ML-DSA": "Module-Lattice Digital Signature (FIPS 204, antes Dilithium): firma post-cuántica basada en retículos.",
    "PQC": "Criptografía post-cuántica: algoritmos clásicos en hardware que se cree resisten a computadores cuánticos.",
    "CRQC": "Cryptographically Relevant Quantum Computer: computador cuántico lo bastante grande para ejecutar Shor contra claves reales.",
    "ECDHE": "Diffie-Hellman efímero sobre curvas elípticas (x25519, P-256). Da PFS pero un computador cuántico lo rompe.",
    "RSA": "Algoritmo de clave pública basado en factorizar enteros grandes. Shor lo rompe en un computador cuántico.",
    "SNI": "Server Name Indication: extensión del ClientHello que indica a qué nombre de host se quiere conectar.",
    "MAC": "Message Authentication Code: etiqueta que prueba que un mensaje no fue alterado.",
    "IV": "Vector de inicialización: valor que evita que dos mensajes iguales produzcan el mismo cifrado.",
    "CBC": "Cipher Block Chaining: modo de cifrado por bloques antiguo, propenso a ataques de relleno (padding oracle).",
    "GCM": "Galois/Counter Mode: modo AEAD de AES, rápido y estándar en TLS 1.2 y 1.3.",
    "TLS": "Transport Layer Security: el protocolo que protege HTTPS.",
    "0-RTT": "Datos enviados en el primer mensaje del cliente, antes de terminar el handshake. Rápido pero repetible.",
    "SCSV": "Signaling Cipher Suite Value: señal que el cliente añade al reintentar con una versión menor, para detectar downgrades.",
    "Shor": "Algoritmo cuántico que factoriza enteros y calcula logaritmos discretos en tiempo polinomial: rompe RSA y ECDH.",
}

# Donde se configura cada opcion en equipos reales (inventario CARAF). {v} se reemplaza por el valor.
_NG = {"x25519": "X25519", "secp256r1": "P-256", "secp384r1": "P-384", "x25519mlkem768": "X25519MLKEM768", "secp256r1mlkem768": "SecP256r1MLKEM768", "secp384r1mlkem1024": "SecP384r1MLKEM1024", "mlkem512": "MLKEM512", "mlkem768": "MLKEM768", "mlkem1024": "MLKEM1024"}
_NGN = {"x25519": "X25519", "secp256r1": "prime256v1", "secp384r1": "secp384r1", "x25519mlkem768": "X25519MLKEM768", "secp256r1mlkem768": "SecP256r1MLKEM768", "secp384r1mlkem1024": "SecP384r1MLKEM1024", "mlkem512": "MLKEM512", "mlkem768": "MLKEM768", "mlkem1024": "MLKEM1024"}
_TLS = {"1.0": "TLSv1", "1.1": "TLSv1.1", "1.2": "TLSv1.2", "1.3": "TLSv1.3"}
_OSSL = {"1.0": "-tls1", "1.1": "-tls1_1", "1.2": "-tls1_2", "1.3": "-tls1_3"}
_SUITE = {
    "aes_128_gcm": ("ECDHE-RSA-AES128-GCM-SHA256", "TLS_AES_128_GCM_SHA256"),
    "aes_256_gcm": ("ECDHE-RSA-AES256-GCM-SHA384", "TLS_AES_256_GCM_SHA384"),
    "chacha20_poly1305": ("ECDHE-RSA-CHACHA20-POLY1305", "TLS_CHACHA20_POLY1305_SHA256"),
    "aes_128_cbc_sha": ("AES128-SHA", None),
    "3des_ede_cbc_sha": ("DES-CBC3-SHA", None),
    "rc4_128_sha": ("RC4-SHA", None),
}
_SIG = {
    "ecdsa_p256": ("openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -keyout k.pem -out c.pem", "ecdsa_secp256r1_sha256"),
    "rsa_pss_2048": ("openssl req -x509 -newkey rsa:2048 -sigopt rsa_padding_mode:pss -nodes -keyout k.pem -out c.pem", "rsa_pss_rsae_sha256"),
    "rsa_pss_3072": ("openssl req -x509 -newkey rsa:3072 -sigopt rsa_padding_mode:pss -nodes -keyout k.pem -out c.pem", "rsa_pss_rsae_sha256"),
    "rsa_pkcs1_2048": ("openssl req -x509 -newkey rsa:2048 -nodes -keyout k.pem -out c.pem", "rsa_pkcs1_sha256"),
    "ed25519": ("openssl req -x509 -newkey ed25519 -nodes -keyout k.pem -out c.pem", "ed25519"),
    "mldsa44": ("openssl req -x509 -newkey ML-DSA-44 -nodes -keyout k.pem -out c.pem   # OpenSSL 3.5+", "mldsa44"),
    "mldsa65": ("openssl req -x509 -newkey ML-DSA-65 -nodes -keyout k.pem -out c.pem   # OpenSSL 3.5+", "mldsa65"),
    "mldsa87": ("openssl req -x509 -newkey ML-DSA-87 -nodes -keyout k.pem -out c.pem   # OpenSSL 3.5+", "mldsa87"),
}


def donde(field, value):
    """Equivalentes reales de una opcion. Devuelve {} si no hay."""
    v = value
    if field == "version":
        return {
            "nginx": f"ssl_protocols {_TLS.get(v, v)};   # y las superiores que quieras permitir",
            "openssl": f"openssl s_client -connect host:443 {_OSSL.get(v, '')}",
            "f5": "Perfil Client SSL → Options List: deshabilitar No TLSv1 / No TLSv1.1 (según la versión de BIG-IP)",
            "imperva": "Sitio/Cloud WAF → Settings → TLS: versión mínima de TLS",
            "apic": "TLS Server Profile (gateway) → Protocols: marcar solo las versiones permitidas",
        }
    if field in ("server_min_version", "client_min_version"):
        return {
            "nginx": f"ssl_protocols {' '.join(x for k, x in _TLS.items() if k >= v)};   # el mínimo es la primera de la lista",
            "openssl": f"openssl s_client -connect host:443 -min_protocol {_TLS.get(v, v)}",
            "f5": "Perfil Client SSL → Options List: 'No TLSv1', 'No TLSv1.1' hasta dejar la mínima deseada",
            "imperva": "Settings → TLS: versión mínima (rechaza clientes por debajo)",
            "apic": "TLS Server Profile → Protocols (servidor) / TLS Client Profile → Protocols (cliente)",
        }
    if field == "kex":
        if v == "rsa":
            return {"nginx": "ssl_ciphers AES128-SHA;   # sin ECDHE = transporte RSA. No lo hagas", "openssl": "openssl s_client -cipher AES128-SHA ...", "f5": "Perfil Client SSL → Ciphers: cadena que contenga suites 'RSA' sin ECDHE", "imperva": "Cipher suites: evitar suites sin ECDHE/DHE", "apic": "TLS Profile → Ciphers: quitar suites TLS_RSA_*"}
        if v in _NG:
            return {
                "nginx": f"ssl_ecdh_curve {_NGN[v]}:X25519:prime256v1;   # nginx con OpenSSL 3.5+ para grupos híbridos",
                "openssl": f"openssl s_client -connect host:443 -groups {_NG[v]}",
                "f5": "Perfil Client SSL → Groups / Named Groups (según versión de BIG-IP); los grupos ML-KEM requieren versión con soporte PQC",
                "imperva": "Depende del plan: el soporte de grupos post-cuánticos se habilita desde el proveedor; consultar al soporte",
                "apic": "TLS Server Profile → ECDH curves / Groups (DataPower); ML-KEM solo en firmware con soporte PQC",
            }
    if field == "suite" and v in _SUITE:
        t12, t13 = _SUITE[v]
        d = {
            "nginx": (f"ssl_ciphers {t12};   # TLS 1.2" + (f"\nssl_conf_command Ciphersuites {t13};   # TLS 1.3" if t13 else "")),
            "openssl": (f"openssl s_client -cipher {t12}" + (f" -ciphersuites {t13}" if t13 else "")),
            "f5": "Perfil Client SSL → Ciphers: cadena de cifrados (p. ej. ECDHE+AESGCM) o un Cipher Group",
            "imperva": "Settings → TLS → Cipher suites: lista permitida",
            "apic": "TLS Server Profile → Ciphers: seleccionar las suites permitidas",
        }
        return d
    if field == "sig" and v in _SIG:
        cmd, alg = _SIG[v]
        return {
            "nginx": f"ssl_certificate c.pem;  ssl_certificate_key k.pem;   # {alg}",
            "openssl": cmd,
            "f5": "Certificate Key Chain del perfil Client SSL: importar el certificado y su clave",
            "imperva": "Subir el certificado personalizado (los tipos aceptados dependen del plan)",
            "apic": "Keystore del gateway: importar certificado y clave en el TLS Server Profile",
        }
    if field == "verify_cert":
        return {"nginx": "proxy_ssl_verify on;  proxy_ssl_trusted_certificate ca.pem;   # nginx como cliente", "openssl": "openssl s_client -verify_return_error -CAfile ca.pem ...", "f5": "Perfil Server SSL → Authenticate: require, con Trusted Certificate Authorities", "imperva": "Validación del origen: activar 'Validate origin certificate'", "apic": "TLS Client Profile → Validate server certificate"}
    if field == "mtls":
        return {"nginx": "ssl_verify_client on;  ssl_client_certificate ca.pem;", "openssl": "openssl s_client -cert cliente.pem -key cliente.key ...", "f5": "Perfil Client SSL → Client Certificate: require + Trusted CAs", "imperva": "Mutual TLS: configurar en el sitio (según plan)", "apic": "TLS Server Profile → Mutual authentication / Validate client certificate"}
    if field == "early_data":
        return {"nginx": "ssl_early_data on;   # y pasar $ssl_early_data al backend", "openssl": "openssl s_client -early_data datos.txt -sess_in sesion.pem", "f5": "Perfil Client SSL → Options: habilitar TLS 1.3 early data (0-RTT), con anti-replay", "imperva": "No suele estar expuesto; confirmar con el proveedor", "apic": "No expuesto por defecto en DataPower; confirmar en tu versión"}
    if field == "anti_replay":
        return {"nginx": "ssl_early_data on;  proxy_set_header Early-Data $ssl_early_data;   # el backend responde 425 si es repetible", "openssl": "-anti_replay / -no_anti_replay (openssl s_server)", "f5": "Habilitar 0-RTT solo con 'Anti-Replay' del perfil", "imperva": "Rechazar 0-RTT en endpoints no idempotentes", "apic": "No exponer 0-RTT en APIs que cambian estado"}
    if field == "fallback_scsv":
        return {"nginx": "Automático en OpenSSL ≥ 1.0.1j; basta con no permitir TLS 1.0/1.1", "openssl": "openssl s_client -fallback_scsv", "f5": "Soportado por defecto en versiones recientes", "imperva": "Gestionado por el proveedor", "apic": "Se activa subiendo la versión mínima en el TLS Profile"}
    return {}


def ataques():
    return ATAQUES


def all_extra():
    where = {}
    from . import knowledge
    for f, opts in knowledge.OPTIONS.items():
        for k in opts:
            w = donde(f, k)
            if w:
                where.setdefault(f, {})[str(k).lower() if isinstance(k, bool) else k] = w
    return {"ataques": ATAQUES, "glosario": GLOSARIO, "donde": where}
