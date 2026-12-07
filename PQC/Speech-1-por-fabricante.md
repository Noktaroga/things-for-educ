# Speech 1 · Configuraciones TLS 1.3 + PQC por fabricante

PDF: Configuraciones-TLS-PQC-por-fabricante.pdf

---

Bueno, este primer documento es de los equipos donde nosotros no metemos la mano directamente. La configuración la hace el owner o el proveedor. Eso no quiere decir que nos quedemos esperando. Si la versión que tienen ya soporta PQC, es pedirles que lo activen. Si no, primero toca actualizar con el fabricante. Y si no encontramos documentación, lo dejamos marcado para investigar.

*(pausa)*

Partamos por AWS, que es lo más simple. En los balanceadores no se puede armar una política a medida. Uno elige de una lista, y AWS ya tiene una con PQC que además sigue aceptando TLS 1.2, así que los clientes viejos no se caen. Lo único es hacerlo en una ventana, porque el cambio puede generar cortes si hay mucho tráfico.

API Gateway va por el mismo lado, con un par de detalles. Al elegir esas políticas te obliga a definir el modo de acceso del endpoint, y el tramo hacia el backend se queda en TLS 1.2 igual. Además, las APIs regionales vienen por defecto con una política bastante antigua, así que vale la pena revisarlas.

CloudFront ya viene con PQC, así que ahí solo hay que ver si lo estamos usando.

*(pausa)*

Con Imperva hay algo interesante. Soporta PQC hacia el cliente y también hacia nuestro servidor, pero lo segundo solo funciona si nuestro servidor está al día. Si no lo está, Imperva vuelve a lo clásico y no pasa nada. O sea, parte del trabajo de Imperva en realidad depende de nosotros.

En F5 todo depende de la versión. Si estamos en una reciente, es agregar el grupo en una regla y asignarla al perfil. Si no, hay que actualizar antes.

DataPower ya tiene dónde configurarlo. API Connect se apoya en DataPower, así que lo que hagamos ahí aplica a los dos.

*(pausa)*

Después vienen los más complicados. IBM i soporta TLS 1.3, pero PQC hay que preguntárselo a IBM. Y de AIX y HP-UX no encontré nada, así que esos quedan pendientes de investigar.

*(pausa)*

Al final, a cada owner le vamos a hacer una sola pregunta: ¿tu versión soporta TLS 1.3 con el grupo híbrido?
