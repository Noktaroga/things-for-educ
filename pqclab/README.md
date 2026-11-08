# PQCLab

Laboratorio local para estudiar TLS 1.0, 1.1, 1.2 y 1.3 antes y después de la criptografía post-cuántica (PQC), con criptografía real, ataques reproducibles, señuelos defensivos y un tutor de IA que enseña paso a paso.

Regla central del proyecto: **toda la IA corre a través del LLM interno de Claude CLI** (`claude`), usando la sesión ya iniciada del usuario. No se usa la API de Anthropic, el SDK `anthropic` ni ninguna API key en ningún componente.

---

## 1. Qué es y para qué sirve

| Pregunta | Respuesta |
|---|---|
| Qué hace | Ejecuta handshakes TLS completos con claves, firmas y cifrado reales, y los muestra mensaje por mensaje. |
| Qué compara | Configuraciones clásicas (RSA, ECDHE, X25519) contra post-cuánticas (ML-KEM, ML-DSA, híbridos). |
| Qué ataca | HNDL, robo de clave, downgrade, BEAST, SWEET32, RC4, Bleichenbacher, replay 0-RTT, certificado alterado, suplantación post-cuántica, amplificación, fragmentación. |
| Qué detecta | Clientes que tocan endpoints señuelo con TLS antiguo, mediante huellas JA3 y JA4. |
| Qué enseña | Cada opción, cada bloque y cada cambio, con ejemplos del mundo real y laboratorios guiados. |
| Dónde corre | Solo en tu equipo, en `127.0.0.1`. |

---

## 2. Arquitectura

```
[Navegador]
    |
    | HTTP
    v
[ui_server  127.0.0.1:8765]
    |-- lab.py        handshakes y ataques con cripto real
    |-- decoy.py      señuelos y huellas JA3/JA4
    |-- learn/        catálogo de fichas y laboratorios
    |-- store.py      SQLite: configs, hallazgos, playbooks, parches, progreso
    |-- pipeline.py   agentes autopromptables
    |-- tutor.py      chat guiado
    |
    v
[llm.py  motor claude_cli]
    |
    | subproceso
    v
[claude -p ... --mcp-config pqclab.mcp.json]   <- tu sesión de Claude CLI, sin API key
    |
    | MCP (stdio)
    v
[mcp_server.py]  expone las herramientas del laboratorio a Claude
```

Claude Desktop y Claude Code también pueden conectarse al mismo `mcp_server.py` y usar el laboratorio directamente.

### Componentes

| Archivo | Responsabilidad |
|---|---|
| `pqclab/primitives.py` | Primitivas: X25519, P-256, P-384, RSA, ML-KEM 512/768/1024, ML-DSA 44/65/87, composite, AES-GCM, ChaCha20, CBC, RC4, PRF TLS y HKDF. |
| `pqclab/lab.py` | Simulador de handshake por versión, validación de configuraciones, ataques, puntaje, presets. |
| `pqclab/decoy.py` | Servidor señuelo local, parser de ClientHello, JA3, JA4, sonda TLS. |
| `pqclab/store.py` | Persistencia SQLite. |
| `pqclab/toolbox.py` | Registro de herramientas que usan los agentes y el MCP. |
| `pqclab/agents.py` | Roles, autoprompt, reflexión, playbooks con rollback. |
| `pqclab/pipeline.py` | Ciclo de agentes y recompensas objetivas. |
| `pqclab/llm.py` | Motor de IA. Único backend: `claude_cli`. Elimina cualquier variable `ANTHROPIC_*` del entorno del subproceso. |
| `pqclab/webapi.py` | Rutas del laboratorio compartidas por la UI de escritorio y la APK. |
| `pqclab/tutor.py` | Tutor contextual y modo guiado. |
| `pqclab/learn/catalog.json` | Fichas de enseñanza. |
| `pqclab/learn/labs/*.json` | Laboratorios guiados. |
| `pqclab/mcp_server.py` | Servidor MCP del laboratorio. |
| `pqclab/ui_server.py` | Servidor HTTP local y API interna de la interfaz. |
| `pqclab/ui/` | Interfaz web estilo Neo Corp 98. |

---

## 3. Motor de IA: Claude CLI

### Por qué así

- Usa el modelo de tu cuenta a través de la sesión iniciada en `claude`.
- No requiere API key ni variables `ANTHROPIC_*`.
- Claude recibe las herramientas del laboratorio por MCP, así que puede ejecutar simulaciones y ataques reales para responder.

### Cómo funciona una pregunta

1. Escribes en el chat de la interfaz.
2. La interfaz envía la pregunta a `POST 127.0.0.1:8765/api/ask` junto con el contexto: pantalla actual, configuración, último resultado y laboratorio activo.
3. `llm.py` lanza:
   ```
   claude -p --output-format stream-json --verbose --mcp-config pqclab_data/claude_mcp.json --strict-mcp-config --allowedTools mcp__pqclab__simulate,... --disallowedTools Bash,Edit,Write
(el prompt completo y el rol se envian por stdin)
   ```
4. Claude razona, llama herramientas del laboratorio vía MCP y responde.
5. `ui_server` transmite la respuesta en vivo al navegador.
6. Si la respuesta incluye pasos, la interfaz los ejecuta en modo guiado.

### Cómo funciona un agente

Cada agente usa el mismo motor:

1. **Autoprompt:** `claude -p` genera la tarea que el propio agente ejecutará.
2. **Acción:** `claude -p` ejecuta la tarea con las herramientas MCP del rol.
3. **Recompensa:** Python la calcula con resultados reales, no con la opinión del modelo.
4. **Reflexión:** `claude -p` reescribe el playbook del agente.
5. **Rollback:** si la recompensa cae durante N ciclos, vuelve al mejor playbook.

### Requisitos

```
claude --version
claude -p "di hola" --output-format json
```

Si ambos comandos responden, el motor está listo.

---

## 4. Pantallas

| # | Pantalla | Qué enseña |
|---|---|---|
| 01 | Handshake | Qué mensajes viajan, cuáles van cifrados, cuántos bytes, cuántos viajes de ida y vuelta. Comparación A vs B. |
| 02 | Ataques | Qué rompe un atacante hoy y qué romperá con un computador cuántico. Evidencia real por ataque. |
| 03 | Comparador | Ranking por seguridad, rendimiento y compatibilidad. |
| 04 | Agentes | Ciclo de automejora, recompensas, playbooks, parches. |
| 05 | Señuelos | Endpoints trampa y huellas de cliente. |
| 06 | Laboratorios | Menú de laboratorios guiados. |
| 07 | Tutor | Chat fijo en todas las pantallas. |

---

## 5. Capa de enseñanza

Todo este conocimiento vive en `pqclab/knowledge.py` y las reglas en `lab.RULES`. No depende de la IA: funciona igual en la APK sin conexion.

### 5.1 Ficha por cada bloque

Cada opción, ataque, agente, mensaje TLS y pantalla tiene una ficha en `learn/catalog.json`:

```json
{
  "id": "kex.x25519mlkem768",
  "nombre": "X25519MLKEM768",
  "que_es": "Intercambio de claves híbrido: ML-KEM-768 más X25519.",
  "que_hace": "Ambos lados derivan un secreto que solo se rompe si se rompen los dos algoritmos.",
  "por_que_existe": "Protege contra HNDL sin depender solo de un algoritmo nuevo.",
  "mundo_real": "Chrome, Firefox y Cloudflare lo negocian por defecto en TLS 1.3.",
  "si_lo_cambias": {
    "x25519": "Pierdes protección post-cuántica. El ataque HNDL pasa a tener éxito.",
    "mlkem1024": "Ganas margen cuántico pero pierdes compatibilidad y el respaldo clásico."
  },
  "error_comun": "Creer que híbrido significa doble cifrado de los datos. Solo el secreto inicial es híbrido.",
  "relacionados": ["attack.hndl", "msg.ClientHello"]
}
```

En la interfaz, cada control tiene un botón `[?]` que abre su ficha en el panel lateral "QUÉ ESTÁS VIENDO".

### 5.2 Motor "qué pasaría si"

Al cambiar cualquier selector, la interfaz:

1. Ejecuta la configuración anterior y la nueva.
2. Muestra la diferencia en puntaje, bytes, RTT y ataques ganados o perdidos.
3. Explica el cambio con la ficha correspondiente.

### 5.3 Configuraciones inválidas

Cada regla de validación devuelve un error estructurado:

```json
{
  "codigo": "PQ_KEX_REQUIERE_TLS13",
  "regla": "Los intercambios ML-KEM e híbridos solo existen en TLS 1.3.",
  "por_que": "TLS 1.2 no tiene extensión key_share; el grupo no se puede negociar.",
  "correccion": {"version": "1.3"},
  "ficha": "rule.pq_tls13"
}
```

La interfaz muestra la regla, el porqué y un botón "aplicar corrección".

### 5.4 Ejemplos del mundo real

Cada pantalla y cada ataque incluye al menos un caso concreto:

| Bloque | Ejemplo |
|---|---|
| HNDL | Un adversario graba hoy el tráfico de un banco y lo descifra cuando exista un computador cuántico. |
| PFS | La filtración de una clave RSA de servidor permite descifrar sesiones antiguas grabadas. |
| Downgrade | Ataques POODLE y FREAK forzaban versiones o suites débiles. |
| ML-DSA | Cadenas de certificados de varios KB que superan límites de QUIC y de middleboxes. |
| Señuelos | Endpoint TLS 1.0 en un rango interno que solo tocan escáneres. |
| mTLS | Comunicación entre microservicios o con un HSM. |

---

## 6. Laboratorios guiados

### 6.1 Formato

Cada laboratorio es un archivo en `learn/labs/`. Agregar un archivo agrega un menú.

```json
{
  "id": "lab03_hndl",
  "titulo": "HNDL: grabar hoy, descifrar mañana",
  "objetivo": "Ver qué sesiones caen ante un adversario cuántico.",
  "nivel": 1,
  "pasos": [
    {
      "explica": "Ejecuta un handshake TLS 1.3 clásico con X25519.",
      "accion": {"pantalla": "attacks", "config": {"version": "1.3", "kex": "x25519"}, "ejecutar": "attack_all"},
      "verifica": {"ataque": "hndl", "success": true},
      "pregunta": "¿Por qué el texto se recupera si TLS 1.3 tiene PFS?",
      "pista": "PFS protege contra el robo de la clave del servidor, no contra romper X25519."
    },
    {
      "explica": "Cambia el kex a x25519mlkem768 y repite.",
      "accion": {"pantalla": "attacks", "config": {"kex": "x25519mlkem768"}, "ejecutar": "attack_all"},
      "verifica": {"ataque": "hndl", "success": false}
    }
  ],
  "resumen": "Solo el intercambio de claves post-cuántico protege los datos grabados."
}
```

La verificación usa resultados reales del laboratorio, no la opinión de la IA.

### 6.2 Laboratorios iniciales

| # | Laboratorio | Aprende |
|---|---|---|
| 01 | Anatomía del handshake 1.2 vs 1.3 | Mensajes, cifrado temprano, RTT. |
| 02 | PFS: robar la clave del servidor | Por qué RSA como intercambio de claves es peligroso. |
| 03 | HNDL | Qué se rompe con un computador cuántico y qué no. |
| 04 | Downgrade y sus defensas | Fallback SCSV, centinela DOWNGRD. |
| 05 | ML-KEM híbrido | Costo en bytes y protección ganada. |
| 06 | ML-DSA y certificados | Tamaño de cadena, amplificación, compatibilidad. |
| 07 | 0-RTT y replay | Velocidad contra repetición. |
| 08 | mTLS | Autenticación de ambos lados. |
| 09 | Señuelos JA3/JA4 | Detección defensiva. |
| 10 | Agentes y automejora | Autoprompt, recompensa, playbook, rollback. |
| 11 | Del laboratorio a CARAF | Qué inventariar en un banco: certificados, KMS, HSM, balanceadores. |

### 6.3 Progreso

SQLite guarda por laboratorio: pasos completados, respuestas, intentos y fecha.

---

## 7. Tutor IA

| Capacidad | Descripción |
|---|---|
| Contexto | Sabe la pantalla, la configuración, el último resultado y el laboratorio activo. |
| Preguntas libres | Responde usando las herramientas del laboratorio para demostrar. |
| Modo guiado | Devuelve pasos que la interfaz ejecuta: resaltar un control, cambiar un valor, ejecutar, explicar. |
| Una idea por paso | Respuestas cortas, explícitas, sin suposiciones. |
| Preguntas de control | Hace preguntas y verifica las respuestas con resultados reales. |
| Errores | Si una configuración es inválida, explica la regla y propone la corrección. |

Formato de pasos que la interfaz entiende:

```json
{"pasos": [
  {"resaltar": "kex", "valor": "x25519", "ejecutar": "simulate", "explica": "..."},
  {"resaltar": "kex", "valor": "x25519mlkem768", "ejecutar": "simulate", "explica": "..."}
]}
```

---

## 8. Agentes

| Agente | Función |
|---|---|
| investigador | Busca en la web borradores IETF, NIST, CVEs y soporte en navegadores. |
| arquitecto | Propone configuraciones que maximizan el puntaje. |
| redteam | Ataca las mejores configuraciones y propone ataques nuevos. |
| juez | Ordena candidatos y se mide contra el juez determinista. |
| laboratorista | Diseña experimentos de un solo factor. |
| integrador | Genera parches de código. |
| tester | Valida parches en copia temporal. |
| deception | Diseña señuelos defensivos. |
| profesor | Nuevo: genera fichas y laboratorios a partir de hallazgos y los valida. |

Ningún parche se aplica sin aprobación humana.

---

## 9. Seguridad del laboratorio

- Todo escucha solo en `127.0.0.1`.
- Los señuelos son solo defensivos. No existe ninguna acción contra terceros.
- Los parches se prueban en una copia temporal antes de poder aprobarse.
- La IA no inventa primitivas criptográficas; solo combina, configura, ataca y mide algoritmos estandarizados.

---

## 10. Plan de trabajo

| Fase | Entrega | Depende de |
|---|---|---|
| 1 | Motor `claude_cli` único. Eliminar SDK `anthropic`, `ANTHROPIC_API_KEY` y modo API. Endpoint `/api/ask` con streaming. Chat básico. Agentes sobre CLI. | Claude CLI instalado y con sesión |
| 2 | `catalog.json`, botones `[?]`, panel "QUÉ ESTÁS VIENDO", errores estructurados con corrección. | — |
| 3 | Motor "qué pasaría si". | 2 |
| 4 | Motor de laboratorios, pantalla 06, labs 01 a 05, progreso. | 2, 3 |
| 5 | Tutor con modo guiado y preguntas de control. | 1, 4 |
| 6 | Labs 06 a 11 y agente profesor. | 4, 5 |

---

## 11. Uso

```
pip install -e .[test]
claude --version
python -m pytest -q tests
python -m pqclab ui
```

Abrir `http://127.0.0.1:8765`.

### Comandos

| Comando | Qué hace |
|---|---|
| `python -m pqclab ui` | Interfaz web. |
| `python -m pqclab mcp` | Servidor MCP del laboratorio. |
| `python -m pqclab run --cycles N` | Ciclos de agentes vía Claude CLI. |
| `python -m pqclab agent <nombre>` | Un agente. |
| `python -m pqclab ask "<pregunta>"` | Pregunta al tutor desde la terminal. |
| `python -m pqclab engine` | Verifica que Claude CLI responde. |
| `python -m pqclab lab <id>` | Ejecuta un laboratorio guiado en terminal. |
| `python -m pqclab simulate <preset>` | Handshake. |
| `python -m pqclab attack-all <preset>` | Todos los ataques. |
| `python -m pqclab compare` | Ranking. |
| `python -m pqclab decoy <puerto>` | Señuelo. |
| `python -m pqclab probe <puerto> --tls 1.0` | Sonda contra un señuelo. |
| `python -m pqclab patches` / `validate <id>` / `approve <id>` | Parches. |
| `python -m pqclab playbook <agente>` / `rollback <agente> <v>` | Playbooks. |

### Claude Code / Claude Desktop

`.mcp.json` en la raíz:

```json
{
  "mcpServers": {
    "pqclab": {"command": "python", "args": ["-m", "pqclab", "mcp"]}
  }
}
```

---

## 12. APK Android

La app movil incluye solo el laboratorio: **Handshake, Ataques y Comparador**. No incluye MCP, tutor, agentes ni señuelos.

| Pieza | Como funciona |
|---|---|
| Motor | El mismo `lab.py` en Python, ejecutado dentro del telefono con Pyodide (Python compilado a WebAssembly). |
| Criptografia | `cryptography` de Pyodide + `kyber-py` y `dilithium-py` (puro Python). |
| Interfaz | La misma interfaz Neo Corp 98 en un WebView. |
| Red | Funciona offline. Solo las fuentes tipograficas usan internet si esta disponible. |
| Puente | `mobile/mobile.js` reemplaza las llamadas HTTP por llamadas directas a `pqclab.webapi.dispatch`. |

### Compilacion

`.github/workflows/apk.yml` en cada push a `main`, tag `v*` o ejecucion manual:

1. Corre los tests.
2. Descarga la ultima version de Pyodide.
3. `mobile/build_web.py` arma la web offline en `android/app/src/main/assets/www`.
4. `mobile/smoke.cjs` ejecuta todos los presets dentro de Pyodide. Si algo falla, no se publica.
5. Gradle compila el APK.
6. Publica el APK en **Releases** del repositorio.

### Instalar en el telefono

1. Abrir `https://github.com/Noktaroga/pqclab/releases/latest` desde el telefono.
2. Descargar `PQCLab-x.y.z.apk`.
3. Permitir "instalar apps desconocidas" para el navegador.
4. Abrir el archivo.

### Firma

Sin secretos configurados, el APK se firma con una clave de depuracion distinta en cada compilacion: para actualizar hay que desinstalar la version anterior. Para firma fija, crear un keystore y guardar en GitHub Secrets: `PQCLAB_KEYSTORE_B64`, `PQCLAB_KEYSTORE_PASSWORD`, `PQCLAB_KEY_ALIAS`, `PQCLAB_KEY_PASSWORD`.

---

## 13. Estado actual

| Pieza | Estado |
|---|---|
| Simulador TLS 1.0 a 1.3, clásico, híbrido y PQC | Hecho |
| 12 ataques con evidencia | Hecho |
| Puntaje y comparador | Hecho |
| Señuelos JA3/JA4 y sonda | Hecho |
| Agentes, playbooks, parches | Hecho, sobre Claude CLI |
| MCP | Hecho |
| Interfaz Neo Corp 98, 5 pantallas | Hecho |
| Motor Claude CLI sin API | Hecho (fase 1) |
| Tutor basico en panel lateral | Hecho (fase 1) |
| APK Android del laboratorio | Hecho |
| Conocimiento integrado: ficha por cada opcion (que hace, que aporta, mundo real, riesgo, seguridad clasica y cuantica) | Hecho (fase 2) |
| Opciones imposibles bloqueadas con su motivo; la version ajusta los demas campos y explica cada ajuste | Hecho (fase 2) |
| Cadena de 6 etapas con estado clasico/cuantico que se actualiza al cambiar opciones | Hecho (fase 3) |
| Ventanas emergentes con efecto medido antes/despues (puntaje, bytes, RTT, vulnerabilidades) | Hecho (fase 3) |
| Laboratorios y tutor guiado | Fases 4 a 6 |
