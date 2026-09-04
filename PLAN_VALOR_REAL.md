# Contexto para mejorar InvestmentOps

## Propósito

Este documento es únicamente un contexto de producto para otra IA. La otra IA debe leerlo, inspeccionar el repositorio real y convertir estos objetivos en un plan técnico detallado, ejecutable y ordenado. Este documento no pretende definir los pasos de implementación.

La otra IA debe comprobar qué existe realmente en el código antes de proponer cambios. No debe asumir que las funciones, rutas o modelos mencionados aquí ya están implementados.

---

## Visión general

InvestmentOps es el proyecto principal que se quiere seguir desarrollando. Ya está bastante avanzado y tiene una arquitectura modular, CLI, orquestador, proveedores de datos e IA, caché, histórico y generación de reportes.

La prioridad es aumentar el valor de InvestmentOps como asistente personal de investigación y vigilancia de inversiones. No se quiere perder tiempo uniendo profundamente InvestmentOps con FinceptTerminal si esa unión no aporta un valor claro.

InvestmentOps debe ayudar a investigar, encontrar oportunidades, revisar el portafolio y avisar al usuario de cambios importantes. La decisión final debe seguir siendo del usuario.

---

## Relación con FinceptTerminal

No se busca fusionar ambos proyectos, copiar uno dentro del otro, crear un tercer CLI intermedio, crear microservicios ni montar una API web solo para conectarlos.

FinceptTerminal seguirá siendo un proyecto independiente para análisis visual, editor de nodos, investigación adicional, exploración de mercados y ejecución manual en el broker.

Si en el futuro se conectan, la integración debe ser ligera, probablemente mediante reportes JSON o un nodo que lea resultados de InvestmentOps. La integración no es el objetivo principal de este proyecto.

---

## Comandos que deben tener valor

La intención no es aceptar que algunos comandos sean poco útiles. Se quiere revisar y mejorar el proyecto para que sus comandos importantes aporten valor real y justifiquen sus costes de datos, IA y tokens.

### `portfolio`

Es un comando que actualmente funciona bien y aporta mucho valor. El usuario lo considera sólido para analizar oportunidades de inversión a medio plazo. Debe tratarse como funcionalidad estable: no se debe reescribir, degradar, simplificar ni cambiar su comportamiento sin una razón concreta y pruebas que demuestren una mejora.

Las mejoras futuras deben ser compatibles y preferentemente aditivas, por ejemplo exportación, histórico, notificaciones o correcciones demostradas. Antes de modificarlo se deben crear o confirmar pruebas de regresión que garanticen que sigue produciendo los resultados que actualmente son útiles.

Debe mostrar, según los datos disponibles, valoración, crecimiento, calidad, salud financiera, riesgos, momentum cuando sea relevante, evidencia y métricas de soporte, fuentes, fechas, limitaciones y una explicación clara y no engañosa.

### `portfolio-review`

Es un comando que actualmente funciona bien y aporta mucho valor. El usuario lo considera sólido para revisar el portafolio actual. Debe tratarse como funcionalidad estable: no se debe reescribir, degradar, simplificar ni cambiar su comportamiento sin una razón concreta y pruebas que demuestren una mejora.

Las mejoras futuras deben ser compatibles y preferentemente aditivas, por ejemplo exportación, histórico, notificaciones o correcciones demostradas. Antes de modificarlo se deben crear o confirmar pruebas de regresión que garanticen que sigue produciendo los resultados que actualmente son útiles.

Debe conservar el análisis detallado y mostrar claramente la evidencia que respalda cada observación.

### `investigate`

Debe mejorar de forma importante. El usuario quiere que `investigate` funcione tan bien como `portfolio` para el horizonte de inversión de uno a dos años.

Debe convertirse en un análisis profundo de una empresa, no en una versión superficial o reducida de otros comandos. Debe incluir, cuando los datos lo permitan:

- identidad y contexto de la empresa;
- salud financiera;
- valoración actual e histórica si existe;
- ingresos y beneficios;
- flujo de caja;
- deuda y liquidez;
- crecimiento;
- calidad del negocio;
- ventajas competitivas;
- posición frente a competidores;
- riesgos;
- noticias y catalizadores;
- escenarios para uno y dos años;
- supuestos del análisis;
- condiciones que invalidarían la tesis;
- limitaciones y datos faltantes;
- interpretación de distintas estrategias de inversión.

Es importante no eliminar las secciones que ya existen para hacer el reporte más corto. El usuario quiere conservar las secciones anteriores que mostraban un análisis profundo de la empresa. La mejora debe organizar, corregir y ampliar el contenido sin perder profundidad.

La IA debe diferenciar claramente entre datos calculados por código, interpretación generada por IA, hipótesis, escenarios e incertidumbre.

### `expectations`

Es el único comando adicional que el usuario considera que tiene cierto potencial, pero actualmente parece demasiado arriesgado o "yolo". El comando parece recomendar demasiado en escenarios optimistas.

Debe revisarse para que no empuje al usuario a tomar riesgos excesivos, muestre escenarios alcista, base y bajista, explique los supuestos de cada escenario, muestre riesgos y pérdida potencial, indique incertidumbre real, muestre qué tendría que ocurrir para que el escenario deje de ser válido, diferencie una expectativa de una recomendación y no presente el escenario optimista como resultado probable sin evidencia.

### Otros comandos

Los otros comandos no deben considerarse automáticamente inútiles ni deben ser conservados sin revisión. Deben analizarse y mejorarse de manera seria.

Para cada comando, la otra IA debe determinar qué problema de inversión intenta resolver, qué datos utiliza, cuánto cuesta ejecutarlo, qué partes son determinísticas, qué partes dependen de la IA, por qué sus resultados actuales pueden ser débiles, si el problema está en datos, scoring, prompts, parsing o presentación, cómo puede convertirse en una herramienta útil y qué resultado demostraría que mejoró.

El objetivo es que los comandos importantes sean útiles y relevantes, no ejecutar comandos que generen sugerencias pobres y gasten dinero o tokens sin aportar información.

### Requisito de concisión y rigor para los comandos secundarios

Los comandos distintos de `portfolio` y `portfolio-review` deben ser concisos, estrictos y selectivos. No deben producir una recomendación de compra o venta por cada pequeña variación de precio, noticia, métrica aislada o cambio de redondeo.

Cada uno debe entregar primero un resumen corto con el resultado principal, los tickers afectados, la evidencia mínima necesaria, la calidad de los datos, el motivo exacto para actuar o no actuar y un enlace al análisis completo cuando sea necesario.

Una señal decisiva solo debe aparecer cuando se cumplan condiciones fuertes y configurables, con datos recientes y suficientes. Si no se alcanza el umbral, el comando debe indicar `NO_ACTION`, `WATCH` o `INSUFFICIENT_DATA`, sin forzar una recomendación.

El sistema debe aplicar anti-ruido global: nunca enviar correos cada pocos segundos, no repetir el mismo evento, imponer un tiempo mínimo entre correos del mismo comando y ticker, agrupar cambios pequeños del mismo ciclo, enviar inmediatamente solo una señal realmente importante o un error grave y registrar por qué una señal fue descartada o suprimida.

El usuario quiere que los comandos secundarios sean útiles, pero no quiere pagar tokens ni recibir correos por resultados insignificantes. La prioridad es precisión, evidencia y valor inmediato, no generar más alertas.

---

## Hallazgo sobre OpenRouter: múltiples API keys

Se quiere estudiar e implementar, si la arquitectura actual lo permite, una lista de API keys de OpenRouter. Si una clave se queda sin tokens, cuota o alcanza un límite de uso, el sistema debería utilizar la siguiente clave disponible.

La implementación debe considerar:

- lista ordenada de claves configuradas de forma segura;
- rotación únicamente ante errores de cuota, límite o agotamiento;
- no rotar ante errores de prompt, datos inválidos o errores permanentes;
- reintentos limitados;
- no duplicar llamadas costosas innecesariamente;
- registro del índice o alias de la clave, nunca de la clave real;
- ocultar secretos en excepciones y logs;
- comportamiento definido cuando todas las claves fallan;
- pruebas con clientes falsos sin consumir API real;
- compatibilidad con la abstracción de proveedores de IA existente.

La rotación debe vivir en la capa común del proveedor y no repetirse dentro de cada comando o agente. La otra IA debe verificar cómo OpenRouter diferencia cuota agotada, rate limit, error temporal, error de autenticación y error permanente antes de decidir cuándo cambiar de clave.

Las claves deben venir de variables de entorno o de configuración local no versionada. Nunca deben aparecer en código, documentación, tests, commits, reportes, correos ni logs.

---

## Sesiones y contexto de IA

La IA no debe mezclar estadísticas de distintos tickers ni reutilizar un contexto conversacional de forma que una empresa contamine el análisis de otra.

Cada resultado debe conservar ticker, empresa, fecha de consulta, fuentes, proveedor y modelo de IA, datos utilizados, limitaciones y análisis generado.

Si el sistema utiliza clientes conversacionales con memoria, debe aislar el contexto por ticker. Si cada comando ya crea un proceso nuevo, no hace falta crear un gestor artificial de sesiones. La otra IA debe comprobar cuál caso aplica realmente.

La IA debe interpretar métricas calculadas por código, no inventar números ni rellenar datos faltantes como si fueran hechos.

---

## Ejecución automática y vigilancia

Se quiere que InvestmentOps pueda ejecutarse durante un rango de horas y repetir sus análisis cada cierto tiempo, configurable por el usuario. Puede ser durante aproximadamente dos horas o el periodo que el usuario elija.

El comportamiento deseado es:

```text
Comienza el horario configurado
        ↓
Ejecuta los comandos seleccionados
        ↓
Guarda resultados y reportes
        ↓
Compara con ejecuciones anteriores
        ↓
Detecta cambios o resultados importantes
        ↓
Envía correos asociados a los comandos
        ↓
Espera el intervalo configurado
        ↓
Repite hasta terminar el horario
```

La otra IA debe decidir, después de revisar el código, si es mejor utilizar ejecuciones independientes mediante el Programador de tareas de Windows o crear un comando `monitor`/`watch` dentro de InvestmentOps. No debe construirse un daemon complejo si una solución sencilla cubre el requisito.

La vigilancia debe ejecutar los comandos configurados de manera controlada, evitar ejecuciones duplicadas, respetar límites de proveedores, guardar fallos parciales y dejar un historial de cada ciclo.

---

## Un correo por comando

La intención es que cada comando ejecutado pueda enviar su propio correo. No se quiere únicamente un resumen global al final.

Cada correo debe indicar nombre del comando, identificador del ciclo, fecha y hora, estado de la ejecución, tickers o posiciones analizadas, resultados importantes, cambios frente al ciclo anterior, posibles señales de compra, venta o revisión, datos faltantes, limitaciones, ubicación o enlace del reporte completo y coste o cantidad de llamadas si es posible calcularlo.

Ejemplos de asuntos:

```text
InvestmentOps: resultado de portfolio
InvestmentOps: resultado de portfolio-review
InvestmentOps: resultado de investigate AAPL
InvestmentOps: resultado de expectations
InvestmentOps: error en earnings-screener
```

Debe existir una forma de evitar enviar el mismo correo repetidamente cuando un ciclo se reintenta o cuando no hay cambios. También debe existir un limitador de frecuencia para impedir correos cada pocos segundos. Debe ser posible configurar por comando y ticker el umbral de importancia, el intervalo mínimo entre avisos, una ventana de silencio y si los resultados se envían individualmente o agrupados.

La política por defecto debe ser conservadora: un comando puede ejecutarse frecuentemente para observar el mercado, pero solo debe mandar correo cuando aparezca una señal nueva, fuerte y respaldada por datos. Los resultados sin acción pueden guardarse en el histórico sin enviar un correo inmediato.

---

## Brevo

Brevo puede ser el proveedor de correo, pero el ejemplo proporcionado usa `EmailCampaignsApi`, que está orientado a campañas de marketing. Para alertas individuales de InvestmentOps se debe estudiar y utilizar la API de **Transactional Email** de Brevo.

La integración debe contemplar remitente verificado, destinatario configurable, contenido HTML y texto plano, asunto específico para cada comando, modo de prueba sin enviar correos reales, reintentos limitados, manejo de errores y límites de API, registro del estado del envío, prevención de duplicados y protección de datos sensibles en el contenido y los logs.

La API key que el usuario compartió en la conversación debe considerarse comprometida. Debe revocarse y generarse una nueva antes de implementar la integración. Nunca se debe guardar una clave real en este archivo, código, tests, Git, reportes, correos ni logs.

La configuración debe utilizar variables de entorno o un archivo local no versionado, por ejemplo:

```text
BREVO_API_KEY
BREVO_SENDER_EMAIL
BREVO_SENDER_NAME
BREVO_ALERT_RECIPIENT
```

---

## Resultados, JSON e histórico

Cada ejecución debe producir un reporte humano y una salida estructurada para automatización, comparación y correos.

El resultado debería poder identificar ciclo de ejecución, comando, estado, fecha de inicio y finalización, ticker o posiciones analizadas, resultados, cambios desde la ejecución anterior, fuentes y fechas de datos, limitaciones, fallos parciales, ruta del reporte y estado del correo enviado.

Ejemplo conceptual:

```json
{
  "run_id": "2026-09-04T09:00:00Z",
  "command": "portfolio",
  "status": "completed",
  "items": [],
  "changes": [],
  "limitations": [],
  "report_path": "reports/portfolio.json",
  "notification": {
    "status": "sent"
  }
}
```

El formato exacto debe adaptarse a los modelos existentes. No se deben crear estructuras duplicadas si el proyecto ya tiene modelos adecuados.

Debe conservarse suficiente histórico para saber qué datos generaron una señal, cuándo fueron consultados, qué modelo se usó y qué correo se envió.

---

## Decisiones de compra y venta

El sistema puede identificar una posible decisión de compra o venta y avisar al usuario, pero inicialmente no debe ejecutar órdenes reales.

Una señal debe distinguirse de una autorización. Los estados conceptuales pueden ser:

```text
OBSERVATION
SIGNAL
REVIEW_REQUIRED
USER_APPROVED
EXECUTED
```

Un correo con `BUY` o `SELL` debe incluir evidencia, horizonte temporal, confianza razonable, incertidumbre, limitaciones y condiciones que invaliden la señal. La decisión final y cualquier orden deben depender del usuario.

La ejecución automática en broker queda fuera del alcance de este trabajo.

---

## Principios de mejora

La otra IA debe investigar la causa de los problemas antes de cambiar prompts de forma superficial. Debe revisar, para cada comando, calidad y actualidad de datos, cálculos determinísticos, normalización, filtros, scoring, pesos, prompts, parsing, tratamiento de datos faltantes, reportes, claridad, coste de APIs, tokens, pruebas existentes, coherencia entre comandos y utilidad para una decisión humana.

Para los comandos secundarios debe priorizar salidas breves y estrictas, umbrales de señal, deduplicación, cooldowns y evidencia mínima antes que textos largos o recomendaciones frecuentes.

No se deben eliminar secciones profundas de `investigate` para reducir tamaño. No se deben convertir opiniones de IA en hechos. No se deben enviar señales con apariencia de certeza cuando los datos son incompletos.

`portfolio` y `portfolio-review` deben considerarse funcionalidad estable y protegida contra regresiones. No deben rehacerse desde cero ni modificarse de forma agresiva. Cualquier cambio sobre ellos debe ser compatible, justificarse con evidencia y validarse con pruebas antes y después.

---

## Resultado que se desea alcanzar

InvestmentOps debe terminar funcionando como un sistema personal que:

- ejecuta análisis útiles durante un horario configurable;
- repite ciclos cada cierto intervalo;
- mejora todos los comandos importantes;
- ofrece un `portfolio` fuerte para medio plazo;
- ofrece un `portfolio-review` útil para la cartera actual;
- ofrece un `investigate` profundo y sólido para uno o dos años;
- hace que `expectations` sea prudente y basado en escenarios;
- evalúa y mejora los demás comandos;
- puede cambiar de API key de OpenRouter ante agotamiento real;
- conserva reportes, datos, cambios y limitaciones;
- envía un correo por cada comando ejecutado;
- usa Brevo de forma segura para correo transaccional;
- avisa de posibles compras o ventas sin ejecutarlas;
- deja al usuario revisar y decidir;
- no necesita fusionarse con FinceptTerminal.

La medida de éxito es la utilidad y confiabilidad de la información, no tener la mayor cantidad de automatización posible ni ejecutar más comandos por sí misma.

---

## Encargo para la otra IA

Usando este contexto, inspecciona InvestmentOps y crea un plan técnico detallado paso a paso para mejorar el proyecto. El plan debe indicar archivos, funciones o clases existentes, cambios propuestos, dependencias, configuración, tests pequeños, riesgos, costes y criterios de éxito.

El plan debe respetar estas condiciones:

- no fusionar InvestmentOps con FinceptTerminal;
- no crear un CLI intermedio sin justificarlo;
- preservar el análisis profundo actual de `investigate`;
- mejorar el horizonte de uno a dos años;
- preservar `portfolio` y `portfolio-review`, que actualmente funcionan bien, y proponer sobre ellos únicamente mejoras compatibles y demostradas;
- mejorar `investigate`;
- revisar y hacer más prudente `expectations`;
- evaluar todos los comandos restantes antes de descartarlos;
- contemplar correos individuales por comando;
- usar Brevo Transactional Email y secretos seguros;
- investigar la rotación de claves de OpenRouter;
- aislar contextos de IA cuando corresponda;
- no ejecutar órdenes reales;
- utilizar pruebas pequeñas y focalizadas;
- separar los cambios que demuestran valor de las mejoras opcionales.
