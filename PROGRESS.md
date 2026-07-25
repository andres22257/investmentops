# PROGRESS.md

**Última actualización:** 2026-07-24

## Última tarea completada

Fase 9, "Diseño de la ejecución programada" → "Definir el mecanismo
local a usar para programar la ejecución (scheduler del sistema
operativo), sin introducir un servidor." (TASKS.md).

### Qué se implementó

`AUTOMATION.md` (nuevo, en la raíz del proyecto, mismo nivel que
`CONFIGURATION.md`). Documenta la decisión: la ejecución periódica de
InvestmentOps se apoyará exclusivamente en el scheduler ya provisto por
el sistema operativo del usuario (`cron`/`launchd`/`systemd` timers en
Linux/macOS, Task Scheduler en Windows), que invoca periódicamente el
mismo comando de CLI ya existente y ya implementado en Fase 8
(`python -m investmentops watchlist run`), sin que el proyecto
introduzca ningún proceso propio de larga duración (descartado
explícitamente: un scheduler en proceso con Python, un servicio/daemon
dedicado, o un servicio en la nube de terceros) ni ninguna dependencia
nueva de scheduling en `pyproject.toml`. Consistente con
`ARCHITECTURE.md` ("CLI-first... no hay servidor, no hay proceso
persistente escuchando peticiones") y con el criterio de no
sobre-diseñar ya aplicado en el resto del proyecto: `watchlist run`
(Fase 8) ya es, por diseño, el tipo de comando que cualquier scheduler
externo necesita (se invoca, hace su trabajo, termina con un código de
salida), por lo que esta tarea no requirió ningún cambio de código.

## Archivos creados o modificados

Creados:
- `AUTOMATION.md` (nuevo)

Modificados:
- `TASKS.md` (una tarea marcada como completada)
- `PROGRESS.md` (este archivo)

## Próxima tarea recomendada

Fase 9, "Diseño de la ejecución programada" → "Documentar los pasos
para que el usuario configure la ejecución periódica en su propio
entorno." (siguiente tarea pendiente de esa misma sección).