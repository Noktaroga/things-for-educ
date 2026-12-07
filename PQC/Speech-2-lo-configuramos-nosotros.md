# Speech 2 · Configuraciones TLS 1.3 + PQC que hacemos nosotros

PDF: Configuraciones-TLS-PQC-lo-configuramos-nosotros.pdf

---

Este segundo documento es el que depende de nosotros. Aquí sí escribimos la configuración.

En todos se parte igual: revisar qué versión de la librería tenemos. Si alcanza, se cambia la configuración. Si no, primero se actualiza. Así de simple.

*(pausa)*

nginx es el que probamos en el laboratorio aislado, fuera del banco. Con la librería nueva fue agregar una línea, y los clientes antiguos siguieron conectando sin problema. Con la librería vieja, la misma configuración ni siquiera levantó. Eso muestra bien que lo importante es la versión, no la configuración.

*(pausa)*

EKS tiene una trampa que vale la pena contar. Los balanceadores que crea el cluster no se configuran en la consola, se configuran en el YAML. Si nadie puso la política, quedan con una bastante antigua, sin TLS 1.3. Y eso pasa aunque la consola diga que el default es otro. Probablemente tengamos varios así.

El ingress que corre dentro del cluster depende de su imagen: si trae la librería nueva, se configura igual que nginx.

*(pausa)*

En Windows llegó PQC este año con los parches, tanto en servidores como en equipos de usuario. Pero viene apagado, así que habría que activarlo, y en el banco eso es por GPO. IIS entra aquí.

En Linux depende de la distro. Las nuevas ya lo traen activado, las LTS anteriores no.

Con las imágenes de contenedor pasa exactamente lo mismo, porque una imagen es una distro por dentro. No hay nada que configurar: es cambiar la imagen base. Ojo con Node, que trae su propia librería: ahí lo que manda es la versión de Node, no la imagen.

*(pausa)*

Y por último JBoss y WebSphere, donde manda Java. Hoy podemos dejar TLS 1.3 bien configurado. Pero PQC llega recién con el JDK 27, y ni Java 17, ni 21, ni el IBM Java 8 de WebSphere lo tienen. En el laboratorio lo intenté forzar en Java 21 y no hubo forma. En WebSphere, además, hay que confirmarlo con IBM.

*(pausa)*

Para resumir este grupo: casi siempre es actualizar primero y después agregar una línea de configuración.
