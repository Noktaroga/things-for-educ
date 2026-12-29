Lámina 1 — ¿Qué es un guardrail?
¿Qué es un guardrail? Para entenderlo, pensemos en algo sencillo. Supongamos que queremos ofrecerles a nuestros clientes un asistente de inteligencia artificial para gestionar reembolsos.

Hasta aquí sabemos para qué queremos utilizar nuestro asistente. Pero también necesitamos establecer ciertos límites: qué información puede recibir, de qué temas puede hablar y qué información puede compartir con nuestros clientes.

Ahora bien, ¿cómo hacemos para que estos límites se respeten? Incorporamos un punto de control que revise tanto la información que recibe el modelo de inteligencia artificial como la que este devuelve.

Ese punto de control es lo que conocemos como guardrail.

Lámina 2 — ¿Cómo aplicaremos los guardrails?
Ahora pensemos un poco más allá de nuestro asistente de reembolsos. El día de mañana podríamos tener un asistente para créditos, otro para inversiones y muchos más.

Cada uno tendrá una función diferente y, por lo tanto, necesitará sus propios límites. Pero también hay información que queremos proteger independientemente de lo que haga cada asistente.

¿Por qué no comenzar por ahí?

Nuestra propuesta es partir con un guardrail base, que reúna aquellas reglas de protección que queremos aplicar a todos nuestros asistentes.

Este será nuestro táctico. A medida que vayamos conociendo las necesidades de cada asistente, podremos incorporar reglas más específicas, hasta llegar a nuestra meta: los guardrails de aplicación.

Lámina 3 — ¿Cómo lo llevaremos a la práctica?
Para llevar esta propuesta a la práctica, volvamos a nuestro asistente de reembolsos.

Dentro de AWS contamos con un servicio llamado AgentCore, que es donde funciona nuestro asistente, y otro llamado Bedrock, que nos permite acceder a los modelos de inteligencia artificial.

Es precisamente Bedrock el que nos ofrece la posibilidad de configurar distintos filtros para establecer los límites de los que venimos hablando.

De todos estos filtros, comenzaremos por aquellos que nos permiten proteger información sensible, detectar contenido dañino e identificar intentos de manipular las instrucciones del modelo.

¿Y cómo hacemos para que todos nuestros asistentes utilicen esta protección?

AWS nos permite hacerlo de forma centralizada, aplicando nuestro guardrail base a las llamadas a los modelos de Bedrock en las cuentas que definamos, sin depender de que cada equipo lo configure por separado.

Lámina 4 — Del alta a producción
Ya tenemos una protección común para nuestros asistentes, pero recordemos que nuestra meta es llegar a los guardrails de aplicación.

¿Cómo sabemos qué protecciones necesita cada asistente?

Volvamos a nuestro asistente de reembolsos. Para definir sus límites, primero necesitamos conocer qué información maneja, qué temas debe abordar, si consulta documentos, qué herramientas utiliza y con qué modelo funciona.

A partir de estas respuestas podremos definir las protecciones que necesita nuestro asistente.

Pero antes de activar estas protecciones en producción, necesitamos comprobar que funcionen correctamente. Comenzaremos detectando incumplimientos, para luego probar el bloqueo de ciertas solicitudes en un ambiente controlado.

Por ejemplo, queremos comprobar que nuestro asistente bloquee una solicitud que contenga un PIN ficticio, pero que siga atendiendo normalmente una solicitud de reembolso.

La idea es proteger al asistente sin afectar la función para la que fue creado.

Lámina 5 — ¿Cuánto cuesta proteger nuestros asistentes?
Volvamos a nuestro asistente de reembolsos. Cada vez que un cliente realiza una consulta, nuestro guardrail revisa tanto la información que recibe el modelo como la respuesta que este genera.

¿Y qué nos cobra AWS por hacer estas revisiones? Principalmente, dos cosas: la cantidad de texto que revisamos y los filtros que utilizamos.

Supongamos que nuestro asistente recibe 1.000 consultas con solicitudes y respuestas cortas. En este escenario, aplicar los filtros de nuestro guardrail base tendría un costo de 0,50 dólares.

Si además incorporamos protecciones específicas para nuestro asistente de reembolsos, como restringir ciertos temas y comprobar sus respuestas contra nuestros documentos, sumaríamos otros 0,40 dólares.

En este ejemplo, proteger 1.000 consultas nos costaría 0,90 dólares. Si llevamos el mismo escenario a 100.000 consultas mensuales, estaríamos hablando de 90 dólares al mes exclusivamente en guardrails.

Ahora bien, para comenzar a implementar nuestra propuesta, necesitamos tomar cuatro decisiones:
- Qué protecciones formarán parte de nuestra base.
- En qué región y con qué nivel de protección las aplicaremos.
- Cómo revisaremos las herramientas que utilizan nuestros asistentes.
- Qué pruebas realizaremos antes de llevarlos a producción.
Con estas decisiones podremos comenzar a implementar nuestro táctico y avanzar progresivamente hacia nuestro objetivo.
