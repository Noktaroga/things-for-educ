# Speech · Presentación TLS + PQC (7 minutos)

Archivo: Presentacion-TLS-PQC.html

---

## 1 · Migración de TLS a criptografía post-cuántica (~45 s)

Quiero partir por el problema. Hoy cualquiera puede grabar tráfico TLS cifrado y guardarlo. No lo puede leer, pero lo puede guardar. Cuando exista un computador cuántico capaz, ese tráfico grabado se va a poder descifrar. A eso se le llama "harvest now, decrypt later".

O sea, lo que viaja hoy por nuestros canales ya está expuesto a futuro. Por eso esto no se puede dejar para cuando llegue el computador cuántico.

## 2 · Qué cambia en TLS y qué no cambia (~50 s)

Un handshake TLS tiene varias fases, y PQC toca solo una: el intercambio de claves. Hoy usamos X25519. Lo que proponemos es X25519MLKEM768, que combina lo clásico con un algoritmo post-cuántico. Si uno de los dos falla, el otro sigue protegiendo.

Hay dos cosas importantes. Esto solo existe en TLS 1.3, así que sin TLS 1.3 no hay PQC. Y por ahora no tocamos certificados, PKI, HSM ni firmas. Eso es otra etapa.

## 3 · Qué debe tener cada equipo que termina TLS (~60 s)

Esto es a lo que apuntamos, concretamente. En cada equipo que termina TLS: TLS 1.3 habilitado, el grupo híbrido primero con X25519 de respaldo, TLS 1.2 solo con suites fuertes, y 1.0 y 1.1 apagados.

Antes de activarlo hay que revisar algunas cosas. La primera es que la librería soporte el grupo, porque sin eso no se puede ni configurar. Después, que las suites de 1.3 y de 1.2 estén configuradas cada una por su lado, y que la llave del certificado, sobre todo si está en HSM, soporte RSA-PSS, que es lo que exige TLS 1.3. También, que los firewalls e IPS del camino acepten un ClientHello más grande, porque con PQC crece bastante. Y además: saber qué usan los clientes, tener logs que muestren el grupo negociado, y tener rollback.

Lo medimos con sslyze, que nos dice si el equipo soporta PQC, y con los logs, que nos dicen cuántas conexiones lo están usando de verdad.

## 4 · Dónde se termina TLS y quién lo configura (~50 s)

Una conexión al banco pasa por varios equipos, y en cada salto puede haber un TLS distinto: Imperva, después el ALB o el F5, después el ingress y al final la aplicación. Cada uno hay que revisarlo por separado.

Los separamos en dos grupos. En el grupo A la configuración la hace el owner o el proveedor: AWS, Imperva, F5 y los productos IBM. En el grupo B la escribimos nosotros: nginx, el ingress de EKS, IIS, JBoss, WebSphere, el sistema operativo y las imágenes.

La regla es la misma para todos: si la versión lo soporta, se configura. Si no, se actualiza. Si no hay documentación, se investiga.

## 5 · Lo que probamos (~70 s)

Para no proponer esto a ciegas, armé un laboratorio aislado, fuera del banco, con nginx y certificados ficticios. No toqué ningún sistema real.

Configuré el servidor como dice la lámina anterior y le conecté distintos clientes. OpenSSL 3.5 negocia PQC. Con .NET 8 en Linux, el mismo programa negocia PQC o no según el OpenSSL del sistema. Node 18 y 20 no lo soportan, ni siquiera forzándolos, y Node 22 y 24 sí. Java 21 tampoco lo soporta: llega recién con el JDK 27. Y eso nos pega directo en JBoss y WebSphere.

Lo más importante es que ningún cliente se cayó. Los que no soportan PQC conectan igual, con el intercambio clásico.

Lo que no alcancé a probar está en la lámina: IIS, JBoss, WebSphere, EKS, imágenes, HSM y firewalls.

## 6 · Lo que documentamos (~40 s)

Todo esto quedó en tres documentos. El primero es por fabricante: tiene los equipos del grupo A, con los pasos y la documentación oficial de cada uno, y es lo que vamos a usar para hablar con los owners. El segundo es lo que configuramos nosotros, para partir sin esperar a nadie. El tercero es la evidencia del laboratorio, con la salida real de cada prueba.

No voy a entrar al detalle ahora. Quedan para consulta.

## 7 · Cómo lo llevamos a AWS (~50 s)

Para AWS hay dos piezas. La primera es una solución que publicó AWS, se llama PQC Readiness Scanner y funciona sobre AWS Config. Revisa todos los ALB, NLB y API Gateway, y marca cuáles no tienen PQC. Nos da el inventario sin escanear uno por uno. No cubre lo que está fuera de AWS, y la tiene que desplegar el equipo cloud.

La segunda es el piloto. Propongo el ALB de gitlab-stage, porque no es producción, tiene clientes reales y el cambio es solo de política. Lo medimos con sslyze y con el log del balanceador, y si algo falla, volvemos a la política anterior.

## 8 · Próximos pasos (~35 s)

Los próximos pasos son tres. En el laboratorio, probar IIS, JBoss, WebSphere, EKS e imágenes. Con los owners, una sola pregunta: ¿su versión soporta TLS 1.3 con X25519MLKEM768? Y en AWS, desplegar el PQC Readiness Scanner y ejecutar el piloto en gitlab-stage.

Eso es todo. Los documentos quedan disponibles para revisarlos.
