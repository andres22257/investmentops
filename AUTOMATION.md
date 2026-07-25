# AUTOMATION.md

# InvestmentOps — Automatización diaria: mecanismo de ejecución programada

Cubre la tarea "Definir el mecanismo local a usar para programar la
ejecución (scheduler del sistema operativo), sin introducir un
servidor" (TASKS.md, Fase 9, "Diseño de la ejecución programada").

Esta tarea es de **diseño/documentación**, no de código: decide **qué**
mecanismo usará el usuario para ejecutar InvestmentOps de forma
periódica sin intervención manual, antes de documentar los pasos
concretos de configuración (tarea siguiente de esta misma sección,
"Documentar los pasos para que el usuario configure la ejecución
periódica en su propio entorno") y de implementar cualquier lógica de
detección de cambios o comando "automatizado" (tareas separadas y
posteriores de esta misma fase, ver TASKS.md, "Detección de cambios" y
"Orquestador y CLI").

## Restricción de partida: `ARCHITECTURE.md` ya excluye un servidor

`ARCHITECTURE.md`, "Fuera de alcance de esta arquitectura": *"No se
define ninguna capa de API REST ni servidor HTTP."* Y, en sus
principios de diseño: *"CLI-first. Todo el sistema se opera desde una
interfaz de línea de comandos. No hay servidor, no hay proceso
persistente escuchando peticiones."* Esta restricción ya excluye,
directamente, cualquier mecanismo de "automatización" basado en un
proceso propio de InvestmentOps que quede corriendo en segundo plano
(polling loop, daemon, servidor de tareas programadas embebido tipo
APScheduler-como-servicio persistente, etc.): ese tipo de proceso
persistente es exactamente lo que `ARCHITECTURE.md` descarta.

Por eso esta tarea no evalúa "qué librería de scheduling en proceso usar
dentro de InvestmentOps", sino "qué mecanismo **externo al proceso**,
ya provisto por el sistema operativo del usuario, puede invocar
InvestmentOps periódicamente".

## Opciones consideradas

- **Scheduler del sistema operativo** (`cron` en Linux/macOS,
  `launchd` en macOS, "Programador de tareas" / `schtasks` en Windows):
  el propio sistema operativo despierta un proceso nuevo de
  InvestmentOps en el horario configurado, ejecuta el comando, y el
  proceso termina. No hay ningún proceso de InvestmentOps corriendo
  entre ejecuciones.
- **Un scheduler en proceso dentro de Python** (ej. la librería
  `schedule`, o un bucle propio con `time.sleep`), que mantenga un
  proceso de InvestmentOps corriendo indefinidamente y dispare la
  investigación en el horario configurado: descartado explícitamente.
  Esto violaría directamente "no hay servidor, no hay proceso
  persistente escuchando peticiones" — sería, en la práctica, un
  servicio de larga duración con su propia lógica de scheduling, el
  mismo tipo de componente que `ARCHITECTURE.md` ya excluye.
- **Un servicio/daemon del sistema operativo dedicado a InvestmentOps**
  (ej. un `systemd` *service* de larga duración, en vez de un `systemd`
  *timer*): descartado por el mismo motivo — introduciría un proceso
  persistente propio del proyecto, no una invocación puntual disparada
  externamente.
- **Un servicio en la nube de terceros** (ej. un cron job alojado, una
  función serverless programada): descartado. Rompería el principio de
  "un solo usuario, todo local" (`ARCHITECTURE.md`) y añadiría una
  dependencia de infraestructura externa que el proyecto no necesita
  para su caso de uso (una herramienta personal, de un solo usuario, que
  corre en el propio equipo del usuario).

## Decisión: scheduler del sistema operativo, invocando el comando ya existente

Se elige que la ejecución programada se apoye **exclusivamente en el
scheduler ya provisto por el sistema operativo del usuario**, sin que
InvestmentOps introduzca ningún proceso propio de larga duración ni
ninguna dependencia nueva de scheduling en el proyecto:

- **Linux/macOS:** `cron` (vía `crontab -e`), o `systemd` *timers*
  (`.timer` + `.service` de tipo `oneshot`, no un servicio persistente)
  como alternativa más moderna en distribuciones que ya usan `systemd`.
  En macOS también es viable `launchd` (`launchctl`) como alternativa
  nativa a `cron`.
- **Windows:** el "Programador de tareas" de Windows (Task Scheduler),
  configurable vía su interfaz gráfica o `schtasks` desde la línea de
  comandos.

En los tres casos, el mecanismo es el mismo en espíritu: el sistema
operativo, en el horario configurado, **lanza un proceso nuevo** que
ejecuta el mismo comando de CLI que el usuario ya podría correr
manualmente hoy (`python -m investmentops watchlist run`, Fase 8, ya
implementado — o el futuro comando "automatizado" de esta misma fase,
ver "Orquestador y CLI" en `TASKS.md`), y ese proceso termina al
finalizar la investigación. No queda ningún proceso de InvestmentOps
corriendo entre una ejecución y la siguiente.

### Por qué esta decisión no requiere ningún cambio de código

`watchlist run` (Fase 8, ya implementado) ya es, por diseño, exactamente
el tipo de comando que un scheduler de sistema operativo necesita: se
invoca, hace su trabajo (re-investigar toda la watchlist y generar sus
reportes), y termina con un código de salida (`main() -> int`, ya
implementado en `investmentops/__main__.py`). No hace falta ningún
"modo servidor" ni ningún flag especial de "modo automatizado" para que
un scheduler externo pueda invocarlo: cualquier mecanismo de
programación del sistema operativo ya puede ejecutar
`python -m investmentops watchlist run` tal cual existe hoy.

Esto es consistente con el criterio de "no sobre-diseñar antes de tener
el caso de uso real" ya aplicado repetidamente en el proyecto (ver
`investmentops/data_layer/market_data.py`,
`investmentops/data_layer/CACHE.md`): no se introduce ninguna
dependencia nueva (ej. `schedule`, `APScheduler`) ni ningún cambio de
arquitectura para resolver algo que el sistema operativo del usuario ya
resuelve de forma nativa y sin costo adicional.

## Qué SÍ es una tarea pendiente de esta fase (fuera de alcance de esta decisión)

- **Documentar los pasos concretos** para que el usuario configure una
  entrada de `cron`/`launchd`/Task Scheduler apuntando al comando de
  InvestmentOps en su propio entorno (rutas absolutas, entorno virtual,
  redirección de salida a un log, etc.): tarea separada y siguiente de
  esta misma sección ("Documentar los pasos para que el usuario
  configure la ejecución periódica en su propio entorno").
- **El comando "automatizado" en sí** (`TASKS.md`, "Orquestador y CLI"
  de esta misma fase: *"Definir la sintaxis del comando que ejecuta la
  investigación completa de la watchlist en modo 'automatizado' (sin
  intervención manual)"* / *"Implementar ese comando..."*): si ese
  comando termina siendo idéntico a `watchlist run` ya existente, o si
  necesita alguna variante (ej. suprimir cierta salida interactiva, o
  incorporar la detección de cambios de la sección siguiente), es una
  decisión de esas tareas, no de esta. Esta tarea solo fija que, sea
  cual sea ese comando, se invocará vía el scheduler del sistema
  operativo — nunca vía un proceso propio de scheduling.
- **La detección de cambios** desde la última ejecución (`TASKS.md`,
  "Detección de cambios" de esta misma fase): no depende de qué
  mecanismo de scheduling se use, y es una tarea completamente
  independiente de esta decisión.

## Fuera de alcance de esta tarea

- Los pasos exactos de configuración por sistema operativo (comandos de
  `crontab`, sintaxis de un `.plist` de `launchd`, capturas de pantalla
  de Task Scheduler): tarea siguiente y separada de esta misma sección.
- Cualquier cambio a `investmentops/__main__.py`, `investmentops/cli/`
  o `investmentops/core/orchestrator.py`: esta tarea no modifica ningún
  código, solo documenta una decisión.
- Sumar cualquier dependencia de scheduling al proyecto (`pyproject.toml`
  sin cambios): explícitamente descartado por la decisión de esta tarea.