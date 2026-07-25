# AUTOMATION_SETUP.md

# InvestmentOps — Automatización diaria: pasos de configuración por entorno

Cubre la tarea "Documentar los pasos para que el usuario configure la
ejecución periódica en su propio entorno" (TASKS.md, Fase 9, "Diseño de
la ejecución programada"), sobre la decisión ya tomada en `AUTOMATION.md`:
apoyarse exclusivamente en el scheduler del sistema operativo del
usuario, invocando el comando de CLI ya existente y ya implementado en
Fase 8 (`python -m investmentops watchlist run`), sin ningún proceso
propio de InvestmentOps corriendo en segundo plano.

Esta tarea es de **documentación pura**: no modifica ningún código,
ningún archivo de configuración del proyecto ni ninguna dependencia. Da
los pasos concretos, por sistema operativo, para que el propio usuario
configure la ejecución periódica en su equipo.

## Antes de configurar cualquier scheduler

Independientemente del sistema operativo, conviene tener a mano:

- **La ruta absoluta al intérprete de Python** que tiene instaladas las
  dependencias del proyecto (ver `pyproject.toml`). Si se usa un entorno
  virtual (`.venv/`, ver `.gitignore`), esta es la ruta al ejecutable de
  Python **dentro** de ese entorno (ej.
  `/home/usuario/investmentops/.venv/bin/python` en Linux/macOS, o
  `C:\Users\usuario\investmentops\.venv\Scripts\python.exe` en Windows),
  no el Python global del sistema — los schedulers del sistema operativo
  no activan entornos virtuales por sí solos.
- **La ruta absoluta a la raíz del proyecto**, donde vive
  `config.local.toml` (ver `CONFIGURATION.md`) y donde se resuelven por
  convención la caché (`.investmentops_cache/`), la watchlist
  (`watchlist.json`) y los reportes (`reports/`, o lo que indique
  `[output].output_dir`). Todos los schedulers de sistema operativo deben
  ejecutar el comando **con ese directorio como directorio de trabajo**
  (`cwd`), o las rutas relativas ya usadas por el proyecto no se
  resolverán correctamente.
- **Confirmar que `config.local.toml` ya existe** en esa ruta, con las
  credenciales necesarias (API keys de datos e IA), y que la watchlist
  (`watchlist add TICKER`, Fase 8) ya tiene al menos una empresa: el
  scheduler no puede completar ninguno de esos pasos por el usuario, son
  prerequisitos de configuración manual, ya cubiertos por tareas
  anteriores del proyecto.
- **Redirigir la salida a un archivo de log**, ya que un scheduler no
  interactivo no muestra `stdout`/`stderr` en ninguna pantalla visible
  para el usuario. Todos los ejemplos de abajo incluyen esa redirección.

## Linux/macOS: `cron`

El mecanismo más simple y ampliamente disponible en Linux y macOS.

1. Abrir el crontab del usuario:

```bash
   crontab -e
```

2. Agregar una línea que invoque el comando todos los días a una hora
   fija (ej. las 07:00), redirigiendo la salida a un log:

```cron
   0 7 * * * cd /ruta/absoluta/a/investmentops && /ruta/absoluta/a/investmentops/.venv/bin/python -m investmentops watchlist run >> /ruta/absoluta/a/investmentops/logs/watchlist_run.log 2>&1
```

   - `cd /ruta/.../investmentops &&` asegura que el comando se ejecute
     con el directorio del proyecto como `cwd` (ver arriba).
   - El log (`logs/watchlist_run.log`) se crea automáticamente si el
     directorio `logs/` ya existe; conviene crearlo una vez de antemano
     (`mkdir -p logs`) para no depender de que `cron` lo haga.

3. Guardar y cerrar el editor: `cron` registra la tarea automáticamente,
   sin necesidad de reiniciar ningún servicio.

## macOS: `launchd` (alternativa nativa a `cron`)

macOS incluye `cron`, pero `launchd` es el mecanismo recomendado por
Apple para tareas programadas de usuario.

1. Crear un archivo `.plist` en
   `~/Library/LaunchAgents/com.investmentops.watchlistrun.plist`:

```xml
   <?xml version="1.0" encoding="UTF-8"?>
   <!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
     "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
   <plist version="1.0">
   <dict>
     <key>Label</key>
     <string>com.investmentops.watchlistrun</string>
     <key>ProgramArguments</key>
     <array>
       <string>/ruta/absoluta/a/investmentops/.venv/bin/python</string>
       <string>-m</string>
       <string>investmentops</string>
       <string>watchlist</string>
       <string>run</string>
     </array>
     <key>WorkingDirectory</key>
     <string>/ruta/absoluta/a/investmentops</string>
     <key>StartCalendarInterval</key>
     <dict>
       <key>Hour</key>
       <integer>7</integer>
       <key>Minute</key>
       <integer>0</integer>
     </dict>
     <key>StandardOutPath</key>
     <string>/ruta/absoluta/a/investmentops/logs/watchlist_run.log</string>
     <key>StandardErrorPath</key>
     <string>/ruta/absoluta/a/investmentops/logs/watchlist_run.log</string>
   </dict>
   </plist>
```

2. Cargar el agente:

```bash
   launchctl load ~/Library/LaunchAgents/com.investmentops.watchlistrun.plist
```

3. Para desactivarlo más adelante:

```bash
   launchctl unload ~/Library/LaunchAgents/com.investmentops.watchlistrun.plist
```

## Linux: `systemd` timers (alternativa moderna a `cron`)

En distribuciones que ya usan `systemd`, un *timer* (`.timer`) junto a
un *service* de tipo `oneshot` (no persistente) es la alternativa
recomendada a `cron`.

1. Crear `~/.config/systemd/user/investmentops-watchlist.service`:

```ini
   [Unit]
   Description=InvestmentOps - re-investigar watchlist

   [Service]
   Type=oneshot
   WorkingDirectory=/ruta/absoluta/a/investmentops
   ExecStart=/ruta/absoluta/a/investmentops/.venv/bin/python -m investmentops watchlist run
   StandardOutput=append:/ruta/absoluta/a/investmentops/logs/watchlist_run.log
   StandardError=append:/ruta/absoluta/a/investmentops/logs/watchlist_run.log
```

2. Crear `~/.config/systemd/user/investmentops-watchlist.timer`:

```ini
   [Unit]
   Description=Ejecuta InvestmentOps watchlist run todos los días a las 07:00

   [Timer]
   OnCalendar=*-*-* 07:00:00
   Persistent=true

   [Install]
   WantedBy=timers.target
```

   `Persistent=true` hace que, si el equipo estaba apagado a la hora
   programada, `systemd` ejecute la tarea pendiente al encender de
   nuevo, en vez de esperar hasta el día siguiente.

3. Habilitar y arrancar el timer (usuario, sin privilegios de root):

```bash
   systemctl --user enable --now investmentops-watchlist.timer
```

Nota: el `.service` es `Type=oneshot` — se ejecuta, termina, y no queda
ningún proceso corriendo entre disparos del timer, consistente con la
decisión ya tomada en `AUTOMATION.md`.

## Windows: Programador de tareas (Task Scheduler)

### Vía interfaz gráfica

1. Abrir "Programador de tareas" (Task Scheduler) desde el menú Inicio.
2. "Crear tarea básica..." → nombre: `InvestmentOps - watchlist run`.
3. Desencadenador: "Diariamente", a la hora deseada (ej. 07:00).
4. Acción: "Iniciar un programa".
   - Programa/script: ruta absoluta al Python del entorno virtual (ej.
     `C:\Users\usuario\investmentops\.venv\Scripts\python.exe`).
   - Argumentos: `-m investmentops watchlist run`.
   - Iniciar en (directorio de trabajo): ruta absoluta a la raíz del
     proyecto (ej. `C:\Users\usuario\investmentops`) — equivalente al
     `cwd`/`WorkingDirectory` ya usado en los ejemplos de Linux/macOS.
5. Finalizar el asistente. Task Scheduler no redirige la salida a un
   archivo por defecto; para capturar logs, usar la variante por
   `schtasks` de abajo (que sí permite envolver el comando con
   redirección), o configurar la acción para invocar un script `.bat`
   intermedio que redirija `stdout`/`stderr`.

### Vía línea de comandos (`schtasks`)

```powershell
schtasks /create /tn "InvestmentOps - watchlist run" /tr "C:\Users\usuario\investmentops\.venv\Scripts\python.exe -m investmentops watchlist run" /sc daily /st 07:00 /sd 01/01/2026
```

Para redirigir la salida a un log, crear un `.bat` intermedio (ej.
`run_watchlist.bat`) que haga `cd` a la raíz del proyecto y redirija con
`>>`, y apuntar `/tr` a ese `.bat` en vez de invocar `python.exe`
directamente.

## Verificación

Tras configurar cualquiera de los mecanismos anteriores, se recomienda:

- Ejecutar el comando manualmente una vez
  (`python -m investmentops watchlist run`) para confirmar que funciona
  antes de depender del scheduler.
- Revisar el archivo de log tras el primer disparo programado, para
  confirmar que el comando corrió con el directorio de trabajo y las
  credenciales correctos.
- Si la ejecución falla por falta de `config.local.toml` o de API keys,
  el mensaje de error ya es legible en consola (ver `investmentops/__main__.py`,
  "Error de configuración: ..."), y aparecerá en el log redirigido.

## Fuera de alcance de esta tarea

- Cualquier cambio de código: esta tarea es puramente documentación de
  configuración externa al proyecto.
- El comando "automatizado" en sí (si difiere de `watchlist run` ya
  existente) y la detección de cambios desde la última ejecución: tareas
  separadas y posteriores de esta misma fase (ver TASKS.md, "Detección
  de cambios" y "Orquestador y CLI").
- Instrucciones para entornos de contenedores (Docker) o servicios en la
  nube: fuera de alcance, ya que `ARCHITECTURE.md` fija el proyecto como
  una herramienta local de un solo usuario.