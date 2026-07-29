# investmentops/data_providers/FINNHUB_HISTORICAL_SUPPORT.md
# Finnhub — soporte de series históricas (Fase 10)

Cubre la tarea "Confirmar (documentado, no necesariamente implementado
en esta tarea) si `FinnhubFundamentalsProvider` soporta series
históricas (`fetch_historical`); si no las soporta, dejar explícito que
el orquestador ya maneja esa ausencia sin fallar (`hasattr(provider,
"fetch_historical")`, ya implementado desde la Fase 3), sin necesidad de
ningún cambio adicional" (TASKS.md, Fase 10, "Primer proveedor de datos
fundamentales alternativo (Finnhub)").

Esta tarea es de **confirmación/documentación**, no de código: revisa el
estado actual de `FinnhubFundamentalsProvider`
(`investmentops/data_providers/finnhub.py`) y del orquestador
(`investmentops/core/orchestrator.py`) para confirmar que la ausencia de
series históricas en Finnhub ya está contemplada sin necesidad de ningún
cambio.

## Estado actual: `FinnhubFundamentalsProvider` NO implementa `fetch_historical`

`FinnhubFundamentalsProvider` (ver `investmentops/data_providers/finnhub.py`,
implementada en la tarea anterior de esta misma sección) implementa
únicamente el método `fetch(ticker) -> RawProviderData`, exigido por el
contrato `DataProvider` (`investmentops.data_providers.contracts`). No
define ningún método `fetch_historical(ticker, period=..., limit=...)`,
a diferencia de `FMPFundamentalsProvider` (ver
`investmentops/data_providers/fundamentals.py`, Fase 3), que sí lo
implementa consultando los mismos endpoints con parámetros `period`/
`limit`.

Esto no es un descuido: la tarea de implementación de
`FinnhubFundamentalsProvider` (ver `FINNHUB_MAPPING.md`, "Fuera de
alcance de esta tarea") ya dejaba explícito que "determinar si Finnhub
soporta series históricas... de forma nativa" quedaba como tarea
separada y posterior — exactamente esta tarea.

### Por qué, en principio, sí sería técnicamente posible

El endpoint que ya usa `FinnhubFundamentalsProvider.fetch`,
`/stock/financials-reported`, acepta el parámetro `freq`
(`"annual"`/`"quarterly"`) y, de hecho, ya devuelve **varios periodos**
en su arreglo `"data"` (ver `finnhub.py`, `fetch()`, que ya itera sobre
`data_points` y construye `income_statement`/`balance_sheet_statement`
con un elemento por periodo que tenga los conceptos necesarios — el
mismo patrón que llevó a la conclusión, en `HISTORICAL_DATA.md` para
FMP, de que "el proveedor ya traía series históricas desde el
principio"). En teoría, un método `fetch_historical` para Finnhub podría
construirse limitando cuántos de esos periodos se conservan (`limit`) y
propagando `freq` como `period`, sin necesitar un endpoint nuevo.

### Por qué no se implementa en esta tarea

Esta tarea, tal como está redactada en `TASKS.md`, es explícitamente de
**confirmación documentada**, "no necesariamente implementado en esta
tarea". No hay hoy ningún caso de uso que exija que Finnhub soporte
series históricas: mientras `[data_providers.fundamentals].provider`
esté en su valor por defecto (FMP) o sin configurar, `fetch_historical`
sigue siendo responsabilidad exclusiva de `FMPFundamentalsProvider`, sin
que Finnhub participe en el motor de tendencia/growth en absoluto.
Implementarlo ahora, sin que nadie lo haya pedido como caso de uso
concreto, iría contra el criterio de "no sobre-diseñar antes de tener el
caso de uso real" ya aplicado repetidamente en el proyecto (ver
`investmentops/data_layer/market_data.py`, `CACHE.md`).

## El orquestador ya maneja esta ausencia sin fallar

`investmentops/core/orchestrator.py` (`investigate`, ver su propio
docstring, "Inclusión del motor de tendencia en `investigate`") ya
condiciona la invocación del motor de tendencia (y, desde la Fase 6, del
motor `growth`) a:

```python
if provider is None or hasattr(provider, "fetch_historical"):
    ...
```

Si un usuario configura Finnhub como proveedor de fundamentales activo
(`[data_providers.fundamentals].provider = "finnhub"`, ver
`PROVIDER_SELECTION.md`) e inyecta una instancia de
`FinnhubFundamentalsProvider` como `provider` a `investigate(...)`, este
chequeo evalúa `False` (`hasattr(provider, "fetch_historical")` es
`False`, ya que la clase no define ese método). En consecuencia:

- El motor de evolución de ingresos y beneficios (`trend_analysis`) y el
  agente de estrategia `growth` **no se intentan** para esa
  investigación.
- **No se registra ningún `ResearchFailure`**: es una limitación de
  capacidad del proveedor configurado, no un fallo en tiempo de
  ejecución de una consulta real — mismo criterio ya documentado
  explícitamente en el propio docstring de `investigate` para
  cualquier proveedor de prueba mínimo que solo implemente `fetch`.
- El resto del flujo (salud financiera, valoración, noticias
  relevantes, comparables, `value`/`quality`) no se ve afectado: cada
  motor tiene su propio `try`/`except` independiente.

Este comportamiento ya estaba implementado desde la Fase 3 (motor de
tendencia) y reutilizado sin cambios en la Fase 6 (agente `growth`); no
requirió ningún ajuste para acomodar a Finnhub, precisamente porque el
chequeo se basa en la **capacidad del objeto** (`hasattr`), no en una
lista cerrada de proveedores conocidos.

## Conclusión

`FinnhubFundamentalsProvider` no soporta series históricas hoy
(`fetch_historical` no implementado), y esa ausencia ya está manejada
correctamente por el orquestador sin necesidad de ningún cambio de
código: el mecanismo `hasattr(provider, "fetch_historical")`, genérico y
ya implementado desde la Fase 3, cubre este caso por diseño.

## Fuera de alcance de esta tarea

- Implementar `fetch_historical` en `FinnhubFundamentalsProvider`: no
  hay caso de uso que lo requiera hoy; si en el futuro se necesita,
  sería una extensión explícita y separada (ver "Por qué, en principio,
  sí sería técnicamente posible" arriba para el camino ya identificado).
- Cualquier cambio a `investmentops/core/orchestrator.py`: el mecanismo
  ya existente (`hasattr`) ya cubre este caso sin modificaciones.
- Registrar Finnhub como proveedor por defecto o cambiar
  `config.example.toml`: fuera de alcance, el comportamiento por
  defecto (FMP) no cambia.