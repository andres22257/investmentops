# PROGRESS.md

**Última actualización:** 2026-07-24

## Última tarea completada

Fase 9, "Diseño de la ejecución programada" → "Documentar los pasos
para que el usuario configure la ejecución periódica en su propio
entorno." (TASKS.md).

### Qué se implementó

`AUTOMATION_SETUP.md` (nuevo, en la raíz del proyecto, junto a
`AUTOMATION.md`). Documenta los pasos concretos, por sistema operativo,
para que el usuario configure la ejecución periódica del comando ya
existente `python -m investmentops watchlist run` (Fase 8): `cron` y
`launchd` en macOS, `cron` y `systemd` timers (`.timer` + `.service`
`oneshot`) en Linux, y Task Scheduler/`schtasks` en Windows. Incluye,
para cada mecanismo, la ruta absoluta al Python del entorno virtual (no
el Python global del sistema, ya que los schedulers de sistema operativo
no activan entornos virtuales), el directorio de trabajo (`cwd`)
apuntando a la raíz del proyecto (de donde se resuelven por convención
`config.local.toml`, la caché, la watchlist y los reportes), y la
redirección de salida a un archivo de log. Es una tarea puramente de
documentación: no se modificó ningún código, archivo de configuración
del proyecto ni dependencia.

## Archivos creados o modificados

Creados:
- `AUTOMATION_SETUP.md` (nuevo)

Modificados:
- `TASKS.md` (una tarea marcada como completada)
- `PROGRESS.md` (este archivo)

## Próxima tarea recomendada

Fase 9, "Detección de cambios" → "Definir qué se considera 'cambio
relevante' desde la última ejecución (ej. nuevas noticias, variación de
valoración por encima de un umbral)." (siguiente tarea pendiente de esa
sección).