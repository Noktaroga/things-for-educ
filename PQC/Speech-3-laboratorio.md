# Speech 3 · Laboratorio TLS 1.3 + PQC

PDF: Evidencia-laboratorio-TLS-PQC.pdf

---

Antes de pedirle algo a los owners, quería ver qué pasa de verdad cuando uno activa PQC. Así que armé un laboratorio aislado, fuera del banco. Tiene servidores nginx locales y certificados de una PKI inventada, "Banco Ficticio". No toqué ningún sistema real.

Como servidor usé solo nginx. Lo que más probé fueron los clientes, porque son los que más se parecen a lo que tenemos: OpenSSL antiguo y nuevo, Java, .NET y Node en varias versiones.

*(pausa)*

La tabla del inicio es el resumen. Lo importante es que ningún cliente se cayó: todos conectaron. La diferencia está en quién negocia PQC y quién no.

*(pausa)*

Ahora el detalle. En la primera captura tengo el mismo nginx dos veces, uno con OpenSSL 3.5 y otro con OpenSSL 1.1.1. Lo hice así para que la única diferencia fuera la librería.

En la segunda está la configuración que cambiamos, que son pocas líneas: TLS 1.3 activo, solo cipher suites fuertes y el grupo híbrido primero.

La tercera es para mí la más importante. Cargo la misma configuración en los dos nginx: con la librería nueva pasa, y con la antigua falla justo en la línea del grupo híbrido. Si la librería no está al día, ni siquiera podemos configurarlo.

*(pausa)*

Después viene el antes y el después con sslyze, la misma herramienta del inventario. Antes, el servidor solo tenía TLS 1.2, aceptaba intercambio RSA y modos CBC, y sslyze lo marca vulnerable a "harvest now, decrypt later". Después tiene TLS 1.2 y 1.3, solo seis suites en total, y el grupo híbrido. sslyze ya lo marca como protegido.

*(pausa)*

Las siguientes son las conexiones. Un cliente con OpenSSL 3.5 negocia X25519MLKEM768, que es el grupo híbrido. Uno con OpenSSL 1.1.1 o uno forzado a TLS 1.2 negocian X25519 normal, y la conexión funciona igual.

El log del servidor muestra con qué grupo entró cada conexión. Eso nos va a servir para medir el avance.

*(pausa)*

Con Java probé la 21. Hasta donde tenemos registrado, en el banco se usa Java 17 o superior para JBoss, e IBM Java 8 en WebSphere. Intenté obligar a Java 21 a usar PQC. Si le dejo solo el grupo híbrido, no conecta, porque no lo reconoce. Si le dejo un respaldo, conecta, pero clásico. Ninguna de las versiones que usamos lo soporta: llega recién con el JDK 27.

*(pausa)*

Con .NET probé la versión 8, runtime 8.0.34, en Linux, y ahí fue distinto. El mismo programa, sin cambiar nada, conectó sin PQC con el OpenSSL del sistema y con PQC cuando le di OpenSSL 3.5. En Linux, .NET depende del sistema operativo o de la imagen. En Windows usa Schannel, igual que IIS, y eso no lo probé.

*(pausa)*

Con Node probé la 18 y la 20, que son las que se usan en el banco, y también la 22 y la 24 para comparar. Node trae su propia librería adentro. La 18 y la 20 traen una versión antigua: conectan sin PQC y, si las fuerzo, fallan. La 22 y la 24 negocian PQC solas, sin configurar nada. Ahí la solución es subir de versión de Node.

*(pausa)*

En resumen: activar PQC en el servidor no rompe a nadie. Y qué cliente lo aprovecha depende de su librería: en Java del JDK, en Node de la versión, y en .NET en Linux del sistema.

Lo que sigue es repetir esta prueba con IIS, JBoss y WebSphere, y después en los equipos reales, de la mano de cada owner.
