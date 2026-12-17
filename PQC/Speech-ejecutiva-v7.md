# Speech · Migración TLS a PQC · ejecutiva (6 láminas)

Archivo: Migracion-TLS-PQC-Ejecutiva-v7.html

---


## 1 · El riesgo

Parto por el riesgo. Lo que viaja cifrado hoy se puede grabar hoy y leer en unos años. Un atacante no necesita romper nada ahora: le basta con guardar el tráfico y esperar a que exista un computador cuántico capaz. Se le llama harvest now, decrypt later.

Este año apareció un elemento nuevo: la inteligencia artificial. Se está usando para buscar atajos matemáticos en los algoritmos, y ya contribuyó a ataques contra versiones reducidas de algoritmos actuales. Las agencias dicen que no es una amenaza inmediata, pero hay expertos que proponen adelantar las fechas de migración a 2028 o 2029.

La referencia oficial es NIST: en 2030 la criptografía actual de clave pública queda obsoleta, y en 2035 queda prohibida.

Para un banco esto importa porque muchos de nuestros datos tienen que seguir siendo confidenciales por años.


## 2 · Qué es una pki

Partamos por la PKI, porque es la base de la identidad en internet.

Cuando un cliente se conecta al banco, necesita saber que del otro lado está realmente el banco y no un impostor. Para eso el servidor presenta un certificado: un documento digital que dice 'este servidor es itau.cl' y que viene firmado por alguien en quien el cliente confía. Ese alguien es una autoridad certificadora, o CA.

Las CA funcionan en niveles. Arriba está la CA raíz. Es la más importante: su certificado viene instalado en los navegadores y en los sistemas operativos, y por eso todos confían en ella. Como es tan valiosa, se guarda protegida y casi nunca se usa directamente.

Para el trabajo del día a día, la raíz firma una CA intermedia. A eso nos referimos con 'respaldo': la raíz certifica que la intermedia es confiable. Y la intermedia es la que firma los certificados de nuestros servidores.

Así se forma una cadena. El certificado del servidor lo firma la intermedia, y la intermedia la firma la raíz. Cuando el cliente se conecta, recorre esa cadena hacia arriba hasta llegar a una raíz que ya conoce. Si la cadena está completa y las firmas son válidas, confía.

Esto existe en dos mundos. La CA pública cubre lo que ven los clientes en internet, y nuestra CA interna cubre los sistemas del banco entre sí.

Todo pasa en tres momentos. Antes, nace la llave del servidor: se genera dentro de un HSM, o en AWS con KMS o ACM. Durante, la CA intermedia firma el certificado. Después, el certificado se instala en el ALB, el F5, Imperva, nginx o IIS, y cada navegador y cada aplicación lo valida en cada conexión.


## 3 · Qué cambia en la pki con pqc

Ahora, qué cambia con PQC.

Hoy todas las firmas de esa cadena son RSA: la de la raíz, la de la intermedia y la del certificado. Con PQC, todas pasan a ML-DSA. Y no se puede cambiar solo un eslabón. Si la raíz sigue siendo RSA, toda la cadena sigue dependiendo de RSA. Por eso hay que construir una cadena nueva completa, raíz incluida, y mantener la actual en paralelo mientras todos los clientes se actualizan.

El tamaño es lo que más complica esto. En cada conexión el servidor no envía solo su certificado: envía también el de la intermedia, una firma de la propia conexión y las firmas de los registros de transparencia. Hoy, con RSA, todo eso suma unos pocos kilobytes. Con ML-DSA, cada certificado lleva unos 5 KB entre llave y firma, y el paquete completo puede superar los 15 KB.

¿Por qué 10 o 15 KB es mucho? El protocolo en sí acepta mensajes mucho más grandes. El límite es práctico. Cuando se abre una conexión, el servidor puede enviar unos 10 paquetes de red, cerca de 14,5 KB, y después tiene que esperar a que el cliente confirme que los recibió antes de seguir. Con RSA, la cadena cabe holgada en ese primer envío. Con ML-DSA no cabe, y el servidor tiene que esperar una ida y vuelta completa extra antes de terminar de conectarse.

Eso trae tres problemas. Primero, cada conexión se demora más, y se nota sobre todo en móviles y en redes con mucha latencia. Segundo, aunque quepa, más datos igual significa más tiempo: las mediciones públicas muestran caídas de rendimiento de dos dígitos con firmas grandes. Y tercero, hay equipos de red, firewalls y clientes antiguos que no esperan mensajes tan grandes y fallan. Como referencia: solo el intercambio de claves post-cuántico, que agrega poco más de 1 KB, ya hizo el handshake cerca de un 4% más lento según mediciones publicadas.

Para resolver el tamaño existe una propuesta: los Merkle Tree Certificates. En lugar de firmar cada certificado por separado, la CA firma de una sola vez un lote grande de certificados, y a cada servidor le entrega una prueba corta de que su certificado está en ese lote. El cliente verifica esa prueba, que es mucho más liviana que una cadena de firmas. Lo está impulsando Chrome para la web pública, y lo van a adoptar las CA públicas. En nuestra CA interna no lo necesitamos, porque ahí controlamos a los clientes y la cadena es corta.

Por último, el intercambio de claves no pasa por la PKI. Ocurre en la conexión y no toca certificados. Por eso lo podemos cambiar antes, y es lo que vemos en la siguiente lámina.


## 4 · De qué familia viene cada algoritmo

Antes de ver qué cambia, conviene saber de dónde viene cada algoritmo, porque eso explica por qué unos caen y otros no.

Todo algoritmo de clave pública se apoya en un problema matemático que es fácil de calcular en un sentido y muy difícil de deshacer. Según ese problema, los algoritmos se agrupan en familias.

La primera familia son las curvas elípticas, que en inglés se llama Elliptic Curve Cryptography, o ECC. De ahí sale el intercambio de claves que usamos hoy: ECDHE, que significa Elliptic Curve Diffie-Hellman Ephemeral. Diffie-Hellman es el método para que dos partes acuerden una llave sin enviarla; 'elliptic curve' indica que el cálculo se hace sobre una curva elíptica; y 'ephemeral' que se usa una llave nueva en cada conexión. X25519 y secp256r1 son las curvas concretas que se usan: X25519 usa la curva llamada Curve25519, y secp256r1 es la curva estándar de NIST, también conocida como P-256. De la misma familia sale ECDSA, que es una firma.

La segunda familia es la factorización entera. Ahí está RSA, que son las iniciales de sus autores: Rivest, Shamir y Adleman. Multiplicar dos números primos enormes es fácil, pero separarlos de nuevo no lo es. RSA se usa para firmar los certificados y, en servidores antiguos con TLS 1.2, también para enviar la llave.

El problema es que un computador cuántico tiene un método conocido desde los años noventa que deshace justamente esos dos problemas: el de las curvas elípticas y el de la factorización. Por eso caen ECDHE, ECDSA y RSA. No es que estén mal implementados; es su base matemática la que deja de ser difícil.

La tercera familia son los retículos, en inglés lattice. Se basan en un problema llamado Module-LWE: encontrar un punto en una red de cientos de dimensiones, con un pequeño error agregado a propósito. Para eso no se conoce ningún atajo cuántico. De esta familia salen los dos estándares nuevos de NIST. ML-KEM, que significa Module-Lattice Key-Encapsulation Mechanism, es el estándar FIPS 203 y antes se llamaba Kyber: sirve para el intercambio de claves. ML-DSA, Module-Lattice Digital Signature Algorithm, es el FIPS 204 y antes se llamaba Dilithium: sirve para firmar. Los números que los acompañan, como 768 o 65, indican el nivel de seguridad.

La cuarta familia son las basadas en hash. De ahí sale SLH-DSA, el FIPS 205, que antes se llamaba SPHINCS+. Es una firma post-cuántica más conservadora, que se reserva por ejemplo para las raíces de las CA.

Abajo está la criptografía simétrica, que no cambia: AES, que significa Advanced Encryption Standard, ChaCha20, y SHA, Secure Hash Algorithm, en sus versiones SHA-2 y SHA-3.

Con esto se puede leer el nombre del grupo que vamos a usar: X25519MLKEM768. Es X25519, de la familia de curvas elípticas, más ML-KEM-768, de la familia de retículos. Combina dos familias distintas: si alguna vez se descubre un problema en una, la otra sigue protegiendo.

Y la diferencia clave entre los dos nuevos: ML-KEM solo sirve para acordar un secreto, y lo usamos en el handshake TLS, también en SSH y VPN. ML-DSA solo sirve para firmar: certificados, CA, código y documentos. RSA hacía las dos cosas. Por eso tiene dos reemplazos distintos, y por eso los cambiamos en momentos distintos: el intercambio ahora y las firmas después.


## 5 · Qué cambia y qué no

Cuando un cliente se conecta al banco, la conexión usa cuatro tipos de algoritmos, cada uno con una tarea distinta: el intercambio de claves, la firma, el cifrado y el hash. No todos están en riesgo.

El primero es el intercambio de claves. Para cifrar, cliente y servidor necesitan tener la misma llave secreta. Pero esa llave no se puede enviar por la red, porque alguien podría copiarla. Lo que hacen es que cada uno genera una parte, se intercambian solo información pública, y con eso los dos calculan la misma llave. La llave nunca viaja. Quien grabe la conversación solo ve las partes públicas.

El problema es que un computador cuántico podría calcular la llave a partir de esas partes públicas. Y con la llave puede descifrar todo lo que se grabó. Hoy ese intercambio se hace con un algoritmo que se llama ECDHE. Lo reemplazamos por ML-KEM, que hace lo mismo pero de una forma que un computador cuántico no puede resolver. Esto es lo que hacemos ahora.

El segundo es la firma. Sirve para que el servidor demuestre que es realmente el banco, a través de su certificado. Hoy se usa RSA. Un computador cuántico también podría romperla, pero eso solo le serviría para hacerse pasar por el banco en una conexión en vivo, en el futuro. No le sirve para leer lo que se grabó. Por eso es menos urgente. La reemplaza ML-DSA, más adelante.

RSA aparece en un segundo lugar: en servidores antiguos con TLS 1.2, también se usa para enviar la llave. Ese uso desaparece con la configuración que proponemos, porque dejamos solo ECDHE y, encima, ML-KEM.

El tercero es el cifrado de los datos. Una vez que hay llave, todo lo que viaja se cifra con AES. El número que acompaña a AES, 128 o 256, es el largo de la llave en bits. Una llave de 256 bits tiene tantas combinaciones posibles que probarlas todas no es viable con ningún computador. Un computador cuántico acelera esa búsqueda, pero solo hasta el equivalente a una llave de 128 bits, que sigue siendo imposible de probar entera. Por eso AES-256 se mantiene. Existe también ChaCha20, una alternativa igual de segura que se usa en equipos sin aceleración para AES.

El cuarto es el hash, SHA. Genera una huella fija de cada mensaje: si cambia un solo carácter, la huella cambia por completo. Así se detecta si algo se alteró en el camino. SHA-256 genera una huella de 256 bits, y con el computador cuántico pasa lo mismo que con AES: el margen baja, pero sigue siendo suficiente. Hoy se usan SHA-256 y SHA-384. SHA-1 ya está retirado y hay que verificar que no quede en uso. SHA-3 existe como alternativa.

NIST, que es la referencia internacional, no incluye ni AES ni SHA en su calendario de retiro.

Abajo se ve por qué todo esto requiere TLS 1.3, la versión más nueva del protocolo. En TLS 1.2, cliente y servidor eligen un paquete cerrado de algoritmos. Por eso los nombres son tan largos: ECDHE-RSA-AES256-GCM-SHA384 lleva en un solo nombre cómo se acuerda la llave, cómo se firma y cómo se cifra. El problema es que ese paquete no tiene espacio para un algoritmo post-cuántico: la forma de acordar la llave viene fija.

En TLS 1.3 el paquete se separó. Por un lado está cómo se cifra y, por otro, cómo se acuerda la llave, que se elige aparte. En esa segunda parte ponemos el híbrido, X25519MLKEM768. Además, TLS 1.3 es más rápido, porque acuerda la llave en una sola ida y vuelta, y el certificado ya viaja protegido. Por eso el primer requisito para PQC es tener TLS 1.3.

Para resumir: la llave se acuerda sin enviarla, y eso es lo que cambia ahora, con ML-KEM. La firma demuestra que somos el banco, y cambia después, con ML-DSA. AES-256 y SHA-256 se mantienen; solo hay que retirar SHA-1 donde quede. Y todo esto requiere TLS 1.3, porque ahí la llave se elige aparte.


## 6 · Qué hacemos ahora y qué después

Ya vimos de dónde viene cada algoritmo y qué cambia. Ahora veamos dónde lo cambiamos.

Cuando un cliente se conecta al banco, la conexión no va directo a la aplicación. Pasa por varios equipos: primero Imperva, después un balanceador de AWS o el F5, después el ingress y al final la aplicación. Cada uno de esos saltos es un tramo, y cada equipo abre y cierra su propio canal cifrado. Eso significa que cada tramo tiene su propio intercambio de claves y hay que cambiarlo por separado. Que un tramo tenga PQC no protege al siguiente.

¿Por dónde partimos? Por el primer tramo, el que va del cliente a Imperva por internet. Es el más expuesto, porque es el que cualquiera puede grabar desde fuera. Ahí está el riesgo que vimos al principio: lo que se graba hoy se puede descifrar después.

En ese tramo dejamos esta configuración. Primero, las versiones: TLS 1.3 activo, porque, como vimos, PQC solo existe en TLS 1.3. Mantenemos TLS 1.2 para los clientes que todavía no tienen 1.3, y apagamos 1.0 y 1.1, que ya son inseguros.

Segundo, el intercambio de claves, lo que llamamos grupos. Ponemos primero X25519MLKEM768, que es el híbrido: combina el algoritmo actual con ML-KEM. Si el cliente lo soporta, se usa ese. Si no, se usa X25519, que es lo que se usa hoy. Por eso nadie se queda sin conexión.

Tercero, el cifrado de los datos, que no cambia: AES y ChaCha20, las mismas cipher suites de siempre en TLS 1.3. En TLS 1.2 dejamos solo las que usan ECDHE.

Los equipos se dividen en dos grupos. En el grupo A el cambio lo hace el owner o el proveedor: Imperva, los balanceadores de AWS y el F5. En el grupo B lo configuramos nosotros: el ingress y las aplicaciones. Y en los dos casos se aplica la misma regla: si la versión del equipo lo soporta, se configura; si no, primero se actualiza.

Hay cosas que tienen riesgo pero que hoy no podemos cambiar, y no depende de nosotros.

Las aplicaciones Java, como JBoss y WebSphere: Java recién incorpora PQC en el JDK 27. Hasta entonces, se puede dejar TLS 1.3, pero no el híbrido.

API Gateway: hacia el backend, AWS solo permite TLS 1.2, y sin TLS 1.3 no hay PQC.

IBM i, AIX y HP-UX: el fabricante no tiene soporte documentado. Hay que preguntarles.

Y los certificados ML-DSA, que vimos en la PKI: las CA públicas todavía no los pueden emitir.

Nada de esto bloquea el primer tramo, que es donde está el mayor riesgo.

En resumen: cada tramo se cambia por separado. Partimos por el que va a internet, porque es el que se puede grabar, con TLS 1.3 y el intercambio de claves híbrido. Y los tramos internos y los certificados vienen después, cuando los fabricantes lo permitan.


## 7 · Pruebas en laboratorio

Antes de proponer esto, lo probamos en un laboratorio aislado, fuera de la red y de los sistemas del banco, con un servidor nginx y certificados ficticios. Fueron cinco pruebas.

Primera: cargamos la misma configuración con la librería antigua, OpenSSL 1.1.1, y con la nueva, OpenSSL 3.5. Con la antigua ni siquiera carga; con la nueva funciona. La versión de la librería es la condición.

Segunda: escaneamos el servidor con sslyze antes y después del cambio. Antes aparecía vulnerable; después, protegido.

Tercera: conectamos clientes nuevos. OpenSSL 3.5, .NET 8 con OpenSSL 3.5 y Node 22 y 24 negociaron el grupo híbrido sin configurar nada.

Cuarta: conectamos clientes antiguos. OpenSSL 1.1.1, Node 18 y 20, y Java 21, incluso forzándolo, no negocian PQC, pero conectan igual con el algoritmo actual. Ninguno se cayó.

Quinta: el log del servidor registra qué grupo usó cada conexión. Con eso podemos medir el avance.


## 8 · Qué necesitamos

Para avanzar necesitamos tres cosas.

Primero, autorizar un piloto en un endpoint que no sea de producción, por ejemplo el balanceador de gitlab-stage. Es un cambio de política, se mide en los logs y se revierte en minutos.

Segundo, apoyo para que los owners y los proveedores de AWS, Imperva, F5 y API Connect nos entreguen la versión de sus equipos y su plan de PQC. Con eso sabemos qué se configura y qué hay que actualizar.

Tercero, acordar un plan por etapas: primero el tramo hacia internet, después los tramos internos y los certificados, con todo terminado antes de 2030.

En AWS tenemos herramientas que facilitan esto. El PQC Readiness Scanner, que funciona sobre AWS Config, hace el inventario de los ALB, NLB y API Gateway y marca los que no tienen PQC. Para activarlo, AWS ya tiene políticas TLS con PQC: las Res-PQ en los balanceadores y las SecurityPolicy con PQ en API Gateway; CloudFront ya lo trae activo. Para medir, los connection logs del ALB registran el intercambio de claves de cada conexión. Y para la etapa de PKI, AWS KMS ya permite firmar con ML-DSA.
