# investmentops/__main__.py
"""Punto de entrada de la CLI: `python -m investmentops`.

Conecta las piezas ya implementadas en `investmentops.cli`: `parse_args`,
`dispatch` y `format_research_result`/`format_research_history`/
`format_research_detail`/`format_watchlist` (traducción del resultado
obtenido a texto simple para consola).

Cubre cinco tareas:

- Fase 1, "CLI": "Implementar mensajes de error legibles en consola ante
  fallos del flujo."
- Fase 2, "Orquestador y CLI": "Implementar el mensaje final en consola
  indicando dónde quedaron guardados los reportes generados."
- Fase 7, "CLI": "Implementar el comando de listado..." — `main()`
  reconoce cuando `dispatch(args)` devuelve una `list[ResearchHistoryEntry]`
  (subcomando `history`), imprimiendo `format_research_history(...)`.
- Fase 7, "CLI": "Implementar el comando de detalle..." — `main()`
  reconoce el subcomando `detail` vía `args.command == "detail"`.
- Fase 8, "CLI": "Implementar el comando para agregar una empresa a la
  watchlist." (esta tarea) — `main()` ahora también reconoce
  `args.command == "watchlist"`, imprimiendo
  `format_watchlist(dispatch_result)` en vez de
  `format_research_result(...)`, ya que `dispatch(args)` devuelve en ese
  caso una `list[str]` (la lista de tickers ya actualizada), no un
  `ResearchResult` ni una `list[ResearchHistoryEntry]`.

## Distinción de tipo de resultado devuelto por `dispatch` (`main()`)

Desde que `dispatch` puede devolver varios tipos según el subcomando
(`ResearchResult`, `tuple[ResearchResult, list[Path]]`,
`ComparisonResult`, `list[ResearchHistoryEntry]`, `ResearchDetail | None`,
`list[str]`), `main()` distingue cada caso **por `args.command`**, no
solo por `isinstance`: tanto `"history"` como `"watchlist"` devuelven un
`list` de Python, por lo que un `isinstance(dispatch_result, list)`
genérico ya no basta para diferenciarlos entre sí. Por eso ambos casos
se comprueban explícitamente contra `args.command`, en el mismo espíritu
ya usado para `"detail"` (que tampoco podía distinguirse por
`isinstance`, ya que su resultado puede ser `None`).

1. **`args.command == "history"`**: imprime `format_research_history(...)`.
2. **`args.command == "detail"`**: imprime
   `format_research_detail(args.ticker, dispatch_result)`.
3. **`args.command == "watchlist"`** (esta tarea): imprime
   `format_watchlist(dispatch_result)`.
4. **`tuple[ResearchResult, list[Path]]`** (`investigate` con
   `--format`): se separan `result`/`report_paths`.
5. **`ResearchResult`** a secas (`investigate` sin `--format`):
   `report_paths` queda vacío.

El caso `ComparisonResult` (subcomando `compare`) sigue sin estar
cubierto por `main()` (tarea separada y pendiente de "Reportes").

## `main(argv=None) -> int`

Sin cambios en su estructura general respecto a versiones anteriores.
"""

from __future__ import annotations

import sys
from typing import Sequence

from investmentops.cli import (
    dispatch,
    format_research_detail,
    format_research_history,
    format_research_result,
    format_watchlist,
    parse_args,
)
from investmentops.config import ConfigError


def main(argv: Sequence[str] | None = None) -> int:
    """Ejecuta el flujo completo de la CLI y devuelve el código de salida.

    Parameters
    ----------
    argv:
        Lista de argumentos de la CLI (sin el nombre del programa). Si
        no se indica, `argparse` toma `sys.argv[1:]` por defecto.

    Returns
    -------
    int
        `0` si el flujo se completó, `1` si `config.local.toml` no se
        pudo cargar (`ConfigError`).

    Raises
    ------
    SystemExit
        Si `argv` contiene argumentos inválidos: comportamiento estándar
        de `argparse`, no capturado por esta función.
    """
    args = parse_args(argv)

    try:
        dispatch_result = dispatch(args)
    except ConfigError as exc:
        print(f"Error de configuración: {exc}", file=sys.stderr)
        return 1

    if args.command == "history":
        print(format_research_history(dispatch_result))
        return 0

    if args.command == "detail":
        print(format_research_detail(args.ticker, dispatch_result))
        return 0

    if args.command == "watchlist":
        print(format_watchlist(dispatch_result))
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