# investmentops/__main__.py
"""Punto de entrada de la CLI: `python -m investmentops`.

Conecta las piezas ya implementadas en `investmentops.cli`: `parse_args`
(parseo y validación del ticker/formato/tickers de comparación),
`dispatch` (invocación al orquestador o a la capa de datos, según el
subcomando) y `format_research_result`/`format_research_history`/
`format_research_detail` (traducción del resultado obtenido a texto
simple para consola, ver TASKS.md, Fase 1, "CLI" y Fase 7, "CLI").

Cubre cuatro tareas:

- Fase 1, "CLI": "Implementar mensajes de error legibles en consola ante
  fallos del flujo." (ya completada, ver PROGRESS.md).
- Fase 2, "Orquestador y CLI": "Implementar el mensaje final en consola
  indicando dónde quedaron guardados los reportes generados." (ya
  completada, ver PROGRESS.md).
- Fase 7, "CLI": "Implementar el comando de listado (empresa, fecha de
  la última investigación)." (ya completada, ver PROGRESS.md) —
  `main()` reconoce el caso en que `dispatch(args)` devuelve una
  `list[ResearchHistoryEntry]` (subcomando `history`), imprimiendo en su
  lugar `format_research_history(...)` en vez de
  `format_research_result(...)`.
- Fase 7, "CLI": "Implementar el comando de detalle, reutilizando los
  generadores de reporte existentes si aplica." (esta tarea) — `main()`
  ahora también reconoce el subcomando `detail` (`args.command ==
  "detail"`), imprimiendo `format_research_detail(args.ticker,
  dispatch_result)` en vez de `format_research_result(...)`, ya que
  `dispatch(args)` devuelve en ese caso un `ResearchDetail | None`, no un
  `ResearchResult`.

## Qué fallos puede dejar escapar `dispatch`

`dispatch` (`investmentops.cli.dispatch`) delega en
`investmentops.core.orchestrator.investigate`/`compare` (o, cuando se
pide `--format`, en `investigate_and_generate_reports`) y, para
`"history"`/`"detail"`, en
`investmentops.data_layer.history.list_research_history`/
`get_research_detail`. `investigate` ya captura internamente
`DataProviderError`, `NormalizationError`, `PromptError`,
`AgentProviderSelectionError` y `AIProviderError`, traduciéndolos a
`ResearchFailure` dentro del propio `ResearchResult` (ver
`investmentops/core/orchestrator.py`). Esos fallos ya se ven reflejados
en la salida de `format_research_result`, no como una excepción: no
requieren manejo adicional aquí.

El único fallo de flujo que sí puede escapar hasta este punto es
`ConfigError` (`investmentops.config.ConfigError`): ocurre si
`config.local.toml` no existe o no es TOML válido, y `dispatch` no lo
recibe pre-cargado (uso normal de `python -m investmentops`, donde
`config=None` y cada pieza del pipeline resuelve la configuración real
por sí misma). `ConfigError` ya trae, en su propio mensaje, la
instrucción concreta para resolverlo (ver
`investmentops/config/__init__.py`: sugiere
`cp config.example.toml config.local.toml`), por lo que este módulo no
necesita reconstruir esa guía: solo debe presentarla de forma clara.
`get_research_detail` (subcomando `detail`) también puede levantar
`CacheError` si el archivo de caché del ticker existe pero está corrupto
o incompleto; este módulo no la captura de forma especial (se propaga
igual que cualquier excepción no anticipada), ya que no forma parte del
alcance ya definido para esta tarea en `TASKS.md`.

## Argumentos inválidos (`argparse`)

Un ticker vacío, un subcomando ausente o desconocido, un valor de
`--format` fuera de `{"markdown", "html", "both"}`, menos de dos tickers
en `compare`, o `--help`, ya terminan el proceso mediante el mecanismo
estándar de `argparse` (mensaje en `stderr` + `SystemExit`, ver
`investmentops/cli/__init__.py`). Este módulo no lo intercepta ni lo
envuelve.

## Distinción de tipo de resultado devuelto por `dispatch` (`main()`)

Desde que `investmentops.cli.dispatch` puede devolver
`ResearchResult | tuple[ResearchResult, list[Path]] | ComparisonResult |
list[ResearchHistoryEntry] | ResearchDetail | None` según el subcomando,
`main()` distingue cada caso antes de decidir qué formatear:

1. **`list[ResearchHistoryEntry]`** (subcomando `history`): se detecta
   con `isinstance(dispatch_result, list)` y se imprime
   `format_research_history(dispatch_result)`, sin ninguna sección
   adicional (los reportes generados solo aplican a `"investigate"`).
2. **`ResearchDetail | None`** (subcomando `detail`, esta tarea): se
   detecta comprobando `args.command == "detail"` (no se puede usar
   `isinstance` de forma fiable, ya que el resultado puede ser `None`) y
   se imprime `format_research_detail(args.ticker, dispatch_result)`.
3. **`tuple[ResearchResult, list[Path]]`** (subcomando `investigate` con
   `--format`): se separan `result`/`report_paths`.
4. **`ResearchResult`** a secas (subcomando `investigate` sin
   `--format`): `report_paths` queda vacío.

El caso `ComparisonResult` (subcomando `compare`) no está cubierto
todavía por `main()`: su impresión en consola sigue siendo una tarea
separada y pendiente de la sección "Reportes" (ver TASKS.md, Fase 5),
mismo alcance ya documentado anteriormente en este módulo.

## `main(argv=None) -> int`

Se extrae el flujo completo a una función `main()` (en vez de dejarlo
solo en el bloque `if __name__ == "__main__":`) para que sea invocable
y probable directamente desde pruebas, sin depender de `sys.argv` real
ni de capturar un proceso completo:

1. `parse_args(argv)`: si los argumentos son inválidos, `argparse`
   termina el proceso por su cuenta (`SystemExit`), sin pasar por el
   `try/except` de esta función.
2. `dispatch(args)`: si tiene éxito, se imprime el texto correspondiente
   según el tipo de resultado (ver arriba), y se devuelve `0`.
3. Si `dispatch` levanta `ConfigError`, se imprime un mensaje legible
   con el prefijo `"Error de configuración: "` en `stderr` (no en
   `stdout`), y se devuelve `1`.

El bloque `if __name__ == "__main__":` solo llama a `main()` y propaga
su código de salida a través de `sys.exit(...)`.
"""

from __future__ import annotations

import sys
from typing import Sequence

from investmentops.cli import (
    dispatch,
    format_research_detail,
    format_research_history,
    format_research_result,
    parse_args,
)
from investmentops.config import ConfigError


def main(argv: Sequence[str] | None = None) -> int:
    """Ejecuta el flujo completo de la CLI y devuelve el código de salida.

    Parameters
    ----------
    argv:
        Lista de argumentos de la CLI (sin el nombre del programa), tal
        como los recibiría `sys.argv[1:]`. Se propaga directamente a
        `parse_args`. Si no se indica, `argparse` toma `sys.argv[1:]`
        por defecto (comportamiento estándar); pensado sobre todo para
        pruebas, que pueden invocar `main(["investigate", "AAPL"])` sin
        depender del proceso real.

    Returns
    -------
    int
        `0` si el flujo se completó (con o sin `failures` parciales
        dentro del `ResearchResult`, con o sin generación de reportes
        según `--format`, al listar el histórico vía `history`, o al
        consultar el detalle vía `detail`), `1` si `config.local.toml`
        no se pudo cargar (`ConfigError`).

    Raises
    ------
    SystemExit
        Si `argv` contiene argumentos inválidos: comportamiento estándar
        de `argparse` (ver `investmentops.cli.parse_args`), no capturado
        por esta función.
    """
    args = parse_args(argv)

    try:
        dispatch_result = dispatch(args)
    except ConfigError as exc:
        print(f"Error de configuración: {exc}", file=sys.stderr)
        return 1

    if isinstance(dispatch_result, list):
        print(format_research_history(dispatch_result))
        return 0

    if args.command == "detail":
        print(format_research_detail(args.ticker, dispatch_result))
        return 0

    if isinstance(dispatch_result, tuple):
        result, report_paths = dispatch_result
    else:
        result, report_paths = dispatch_result, []

    print(format_research_result(result))

    if report_paths:
        print()
        print("Reportes generados:")
        for path in report_paths:
            print(f"  - {path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())