# investmentops/data_providers/PROVIDER_SELECTION.md
# Selección de proveedor de datos fundamentales vía configuración local (Fase 10)

Cubre la tarea "Documentar la decisión de mecanismo de selección de
proveedor de datos fundamentales vía configuración local, reutilizando
el campo `provider` ya presente (hoy decorativo) en
`[data_providers.fundamentals]` de `config.example.toml`/
`config.local.toml`..." (TASKS.md, Fase 10, "Diseño del mecanismo de
selección/factory para proveedores de datos").

Esta tarea es de **diseño/documentación**, no de código: decide el
mecanismo antes de implementarlo (tareas siguientes de esta misma
sección: `investmentops/data_providers/factory.py` y la función de
resolución). No se modifica ningún archivo de código en esta tarea.

## Contexto: el lado de IA ya resolvió este mismo problema

`investmentops.ai_providers` ya tiene, desde la Fase 1, el mecanismo
completo de selección + factory para proveedores de IA:

- `investmentops.ai_providers.selection.resolve_agent_provider`
  resuelve, para cada agente, *qué nombre* de proveedor le corresponde
  (mirando `[agents]` y cayendo a `[ai_providers.default].provider`).
- `investmentops.ai_providers.factory.build_ai_provider` traduce ese
  nombre a la clase concreta (`_PROVIDER_FACTORIES`), instanciándola con
  la configuración ya cargada.

El lado de datos (`investmentops.data_providers`) no tiene todavía este
mecanismo: hoy, `fetch_raw_data`/`fetch_raw_historical_data`
(`investmentops/core/orchestrator.py`) instancian directamente
`FMPFundamentalsProvider(config=config)` cuando no se inyecta un
`provider` explícito, sin pasar por ninguna resolución de nombre. El
campo `provider` que ya existe en `[data_providers.fundamentals]` de
`config.example.toml` (`provider = ""  # ej. "example_provider"`) es,
hoy, puramente decorativo: nada lo lee.

Esta tarea decide el mecanismo de selección para datos fundamentales,
siguiendo el mismo patrón ya probado del lado de IA, pero adaptado a una
diferencia clave (ver "Por qué no se reutiliza `[agents]` tal cual" más
abajo).

## Decisión: leer `[data_providers.fundamentals].provider`, con `"fmp"` como valor por defecto

Se reutiliza el campo `provider` ya presente en
`[data_providers.fundamentals]` (`config.example.toml`), dándole ahora
un significado real:

- **Si `[data_providers.fundamentals].provider` está vacío, ausente, o
  la sección `[data_providers.fundamentals]` no existe**: se usa
  `"fmp"` — el mismo comportamiento actual, sin ningún cambio para
  quien no configure nada nuevo. Esto es explícito y deliberado: el
  MVP de Fase 1 nunca exigió llenar ese campo (`config.example.toml` lo
  deja como ejemplo comentado, `provider = ""`), y esta fase no debe
  romper esa expectativa.
- **Si tiene un valor reconocido** (ej. `"finnhub"`, una vez
  implementado en una tarea posterior de esta misma sección): se usa el
  proveedor correspondiente.
- **Si tiene un valor no reconocido** (ej. un nombre mal escrito o un
  proveedor todavía no implementado): la función de resolución (tarea
  de implementación siguiente) no decide aquí el mecanismo exacto de
  error — pero, siguiendo el mismo criterio ya aplicado en todo el
  proyecto ("no inventar/aproximar en silencio"), debe señalarlo
  explícitamente (la fábrica, no la resolución, es quien típicamente
  detecta esto — ver "División de responsabilidades" abajo), nunca
  caer en silencio a FMP ni a ningún otro proveedor no solicitado.

## Por qué no se reutiliza `[agents]` tal cual

`[agents]` (IA) mapea *un proveedor por agente*, porque hay varios
agentes de análisis (`financial_health`, `valuation`, `value`, `growth`,
`quality`, ...) que pueden, en principio, usar proveedores de IA
distintos entre sí en la misma investigación. Los datos fundamentales
no tienen ese mismo patrón: hay **un único proveedor de datos
fundamentales activo a la vez** para todo el sistema (todo el
`ResearchResult` de una empresa se construye con las mismas cifras
fundamentales, vengan de donde vengan) — no tiene sentido, ni lo pide
ningún caso de uso actual, que "salud financiera" consulte FMP mientras
"valoración" consulta Finnhub para la misma empresa en la misma
investigación.

Por eso el mecanismo aquí es más simple que `resolve_agent_provider`:
una única lectura de `[data_providers.fundamentals].provider`, sin
ningún mapeo por agente ni por motor. No se introduce una sección
`[data_providers]` de nivel superior con un campo `default` (como sí
existe `[ai_providers.default]`): con un único proveedor activo, el
campo `provider` de la propia sección `[data_providers.fundamentals]`
ya es suficiente, sin necesitar una capa de indirección adicional que
ningún caso de uso pide todavía.

## División de responsabilidades (mismo patrón que IA)

Siguiendo exactamente la misma separación ya usada en
`investmentops.ai_providers`:

- **`resolve_fundamentals_provider(config) -> str`** (tarea de
  implementación siguiente): lee `[data_providers.fundamentals].provider`
  y devuelve el nombre a usar (`"fmp"` si está vacío/ausente). Esta
  función **no** valida que el nombre devuelto tenga una integración
  concreta implementada — eso no es su responsabilidad, igual que
  `resolve_agent_provider` tampoco valida que el proveedor de IA
  resuelto tenga una clase concreta en `_PROVIDER_FACTORIES`.
- **`build_fundamentals_provider(provider_name, *, config=None) ->
  DataProvider`** (tarea de implementación siguiente, en
  `investmentops/data_providers/factory.py`): traduce el nombre ya
  resuelto a la clase concreta (`_PROVIDER_FACTORIES` de datos, mapeo
  `{"fmp": FMPFundamentalsProvider}` inicialmente), instanciándola con
  `config`. Es esta función la que levanta `DataProviderError` si el
  nombre no tiene una integración concreta implementada — mismo
  criterio exacto que `build_ai_provider`/`AIProviderError`.

Esta separación (resolución de nombre vs. construcción de instancia) es
la misma ya probada y documentada en
`investmentops/ai_providers/EXTENDING.md` ("Quién decide qué clase
concreta instanciar"), reutilizada aquí sin reinventar el patrón.

## Dónde se conecta con el orquestador

Esta tarea **no modifica** `investmentops/core/orchestrator.py`. La
conexión (`fetch_raw_data`/`fetch_raw_historical_data` usando
`build_fundamentals_provider(resolve_fundamentals_provider(config),
config=config)` en vez de instanciar `FMPFundamentalsProvider`
directamente, solo cuando no se inyecta un `provider` explícito) es el
contenido de las tareas siguientes de esta misma fase ("Conexión del
factory de datos con el orquestador"), no de esta tarea de diseño.

Cuando se inyecta un `provider` explícito (como ya hacen todas las
pruebas existentes de `investigate`/`fetch_and_normalize`/`compare`/
`run_watchlist`), ese proveedor inyectado sigue teniendo prioridad
absoluta sobre cualquier resolución por configuración — mismo criterio
ya aplicado en `fetch_raw_data`/`fetch_and_normalize` desde la Fase 1
(`provider if provider is not None else FMPFundamentalsProvider(...)`).
Esto es lo que garantiza que ninguna prueba existente deba modificarse
al conectar el factory.

## Actualización de `config.example.toml`

El campo `provider` en `[data_providers.fundamentals]` ya existe desde
la Fase 1 (`provider = ""  # ej. "example_provider"`); esta tarea de
diseño no requiere modificarlo todavía (el comentario de ejemplo se
actualizará, si hace falta, en la tarea de implementación de un
proveedor alternativo concreto, ej. Finnhub). El campo ya deja claro,
desde su propio comentario, que es de texto libre y opcional.

## Fuera de alcance de esta tarea

- Implementar `resolve_fundamentals_provider`: tarea separada y
  siguiente de esta misma sección.
- Implementar `investmentops/data_providers/factory.py`/
  `build_fundamentals_provider`: tarea separada y siguiente de esta
  misma sección.
- Modificar `investmentops/core/orchestrator.py`
  (`fetch_raw_data`/`fetch_raw_historical_data`): tareas separadas de
  la sección "Conexión del factory de datos con el orquestador".
- Cualquier proveedor de datos fundamentales alternativo concreto (ej.
  Finnhub): tareas separadas y posteriores de "Primer proveedor de
  datos fundamentales alternativo (Finnhub)".
- Extender este mismo mecanismo a proveedores de noticias o
  comparables: explícitamente fuera de alcance de toda la Fase 10 (ver
  TASKS.md, "Fuera de alcance de esta fase").