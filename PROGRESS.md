# PROGRESS.md

**Última actualización:** 2026-07-24

## Última tarea completada

Fase 7, "CLI" → "Implementar el comando de detalle, reutilizando los
generadores de reporte existentes si aplica." (TASKS.md).

### Qué se implementó

Sobre la sintaxis ya fijada en `investmentops/cli/DETAIL_CLI.md`: se
agregó el subcomando `detail TICKER` como cuarto subparser de la CLI,
junto a `investigate`/`compare`/`history`, sin modificar ninguno de los
tres.

`investmentops/cli/__init__.py`:
- `build_parser` agrega el subparser `detail`, con un único argumento
  posicional obligatorio `ticker` (validado con `_validate_ticker`,
  reutilizada sin cambios; sin normalizar a mayúsculas en esta capa).
- `dispatch` reconoce `args.command == "detail"`, invocando
  `investmentops.data_layer.history.get_research_detail(args.ticker,
  config=config)` (ya implementada) y devolviendo el `ResearchDetail |
  None` obtenido tal cual. No usa `provider` (no dispara consultas a
  proveedores externos).
- `format_research_detail(ticker, detail)` (nueva): traduce el resultado
  a texto plano para consola. **Decisión clave:** no reutiliza
  `render_markdown`/`render_html` (justificada inline en el docstring
  del módulo) — `ResearchDetail` son los datos normalizados de entrada
  ya cacheados (sin hallazgos de IA ni `AnalysisProvenance`), una forma
  de dato distinta de `ResearchResult`, que es lo que esos generadores
  consumen; forzar `ResearchDetail` a través de ellos exigiría inventar
  una procedencia de IA inexistente. Muestra cada una de las cinco
  secciones posibles (`financial_statement`, `market_data`,
  `financial_statement_series`, `news`, `comparables`) si está presente,
  omitiendo las ausentes sin inventar contenido; indica explícitamente
  "No hay ninguna investigación previa guardada para '<ticker>'." si
  `detail` es `None`.

`investmentops/__main__.py`:
- `main()` ahora distingue el subcomando `detail` comprobando
  `args.command == "detail"` (no se puede usar `isinstance`, ya que el
  resultado de `dispatch` puede ser `None`), imprimiendo
  `format_research_detail(args.ticker, dispatch_result)` en vez de
  `format_research_result(...)`.

Se agregó `investmentops/tests/test_cli_detail.py` cubriendo parseo,
`dispatch` (con/sin caché existente) y `format_research_detail` (todas
las secciones, secciones ausentes, lista de noticias vacía cacheada,
ticker sin histórico, y confirmación de que no se usa marcado
Markdown/HTML).

## Archivos creados o modificados

Creados:
- `investmentops/tests/test_cli_detail.py`

Modificados:
- `investmentops/cli/__init__.py`
- `investmentops/__main__.py`
- `TASKS.md` (una tarea marcada como completada)
- `PROGRESS.md` (este archivo)

## Próxima tarea recomendada

Fase 8, "Watchlist" → "Definir la estructura de almacenamiento local de
la watchlist (lista de tickers, sin datos de portafolio)." — con esta
tarea completada, la Fase 7 (Registro personal de investigaciones) queda
íntegramente implementada.