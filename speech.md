Lámina 1. Guardrails para la IA
Cuando utilizamos una herramienta como ChatGPT o cualquier chatbot de inteligencia artificial, básicamente interactuamos con un asistente al que le hacemos una pregunta y nos entrega una respuesta.

Este es el flujo tradicional de interacción con la IA, pero ¿cómo establecemos límites sobre lo que se le puede preguntar y lo que puede responder?

Es aquí donde entra el concepto de guardrail, que podemos entender como una capa de seguridad que nos permite establecer y aplicar lineamientos sobre las preguntas que recibe la IA y las respuestas que entrega.
Lámina 2. ¿Qué es un guardrail y qué puede evaluar?
Para establecer estos límites, los guardrails cuentan con distintos controles que podemos configurar según lo que necesitemos proteger.

Por ejemplo, podemos identificar datos personales, restringir ciertos temas de conversación, filtrar palabras y contenido inapropiado e incluso detectar intentos de manipular las instrucciones del modelo.

También podemos evaluar si las respuestas están fundamentadas en la información que le proporcionamos al modelo o si cumplen con determinadas reglas que hemos definido.

Dependiendo del control, podemos revisar la consulta antes de que llegue al modelo, la respuesta antes de que llegue al usuario, o ambas.
Lámina 3. Nuestra estrategia de guardrails
Si llevamos lo que acabamos de ver al contexto del banco, hoy todas nuestras iniciativas de inteligencia artificial se están desplegando sobre una misma plataforma, Amazon Bedrock AgentCore.

Sin embargo, actualmente no contamos con una capa de seguridad transversal que nos permita aplicar estos controles a todas nuestras iniciativas.

Para abordar esta necesidad, vamos a aprovechar una capacidad que AWS ya nos ofrece, Amazon Bedrock Guardrails.

Como primer paso, lo que buscamos es definir un guardrail base que nos permita aplicar los mismos lineamientos de seguridad a todas las iniciativas.

Ahora bien, ¿en qué punto incorporamos esta capa de seguridad?
Lámina 4. Táctico: un guardrail base en todos los Gateway
Si lo que buscamos es aplicar un mismo conjunto de controles de seguridad a todos nuestros agentes, necesitamos definir en qué punto de la interacción vamos a aplicar esos controles.

En nuestra arquitectura contamos con un componente llamado Gateway, que podemos entender como una puerta de acceso a través de la cual canalizamos las solicitudes hacia nuestros agentes y recibimos sus respuestas.

Es precisamente en este punto donde proponemos incorporar nuestro guardrail base, de manera que podamos revisar las consultas antes de que lleguen al agente y las respuestas antes de que lleguen al usuario o servicio.

De esta forma, buscamos que cada nueva iniciativa cuente con los mismos lineamientos de seguridad, a través de su Gateway.
Lámina 5. Meta: evolución de la protección
Con el táctico, lo que buscamos es que todas las iniciativas cuenten con un mismo guardrail base.

Pero no todos los agentes hacen lo mismo. Algunos pueden consultar información, otros ejecutar operaciones o interactuar directamente con nuestros clientes. ¿Es suficiente la misma protección para todos?

Para evolucionar esta solución estamos evaluando dos caminos: incorporar una herramienta externa o ajustar la configuración de los guardrails según las capacidades y riesgos de cada agente.

Más allá de la alternativa que definamos, la meta es contar con una protección acorde a las necesidades de cada iniciativa.
Lámina 6. Cierre
Si volvemos al ejemplo con el que comenzamos, lo que buscamos es establecer límites sobre las interacciones que tenemos con la inteligencia artificial.

Nuestra propuesta es comenzar con una protección común para todos nuestros agentes y evolucionar hacia una protección ajustada a las necesidades de cada uno.

De esta manera, buscamos acompañar el crecimiento de nuestras iniciativas de inteligencia artificial desde la perspectiva de seguridad.

Duración estimada del relato completo: entre 4 y 5 minutos, sin contar las pausas para acompañar las animaciones o responder preguntas.
