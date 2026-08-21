# Análisis de Proveedores de Datos e Inconsistencias

## Estado Actual de Proveedores de Datos

### 1. Proveedores de Fundamentales

**En factory.py:**
- FMP (Financial Modeling Prep) ✓ Registrado
- yfinance ✓ Registrado  
- Finnhub ✗ Implementado pero NO registrado en factory

**Problema:** Finnhub tiene implementación completa en `finnhub.py` pero NO está en `_PROVIDER_FACTORIES` del factory. Esto significa que aunque el código existe, no se puede usar.

**Default provider:** El default es "yfinance" en `selection.py`, pero con la API key de FMP proporcionada, quizás debería ser FMP.

### 2. SEC EDGAR

**Estado:** ✓ Implementado y en uso
- Módulo `sec_edgar.py` completo
- Usado en `earnings_screener.py` para fallback de earnings
- Usado en `core/orchestrator.py` para contexto regulatorio
- Funciones principales: `fetch_filings_metadata`, `analyze_filings_for_insights`, `resolve_ticker_cik`

**Uso:**
- Contexto regulatorio en reports
- Fallback para earnings data cuando yfinance falla
- Insider trading (Form 4)
- Guidance analysis

### 3. Yahoo Query (yfinance)

**Estado:** ✓ Implementado y registrado
- Proveedor `YahooFinanceFundamentalsProvider` completo
- Registrado en factory como "yfinance"
- Default provider actualmente

## Inconsistencias Encontradas

### 1. Finnhub Implementado pero No Registrado
**Problema:** `FinnhubFundamentalsProvider` existe en `finnhub.py` pero NO está en `_PROVIDER_FACTORIES` del factory.

**Impacto:** Aunque el código existe, no se puede usar a través del sistema de selección de proveedores.

**Solución:** Agregar `"finnhub": FinnhubFundamentalsProvider` a `_PROVIDER_FACTORIES` en `factory.py`.

### 2. Default Provider vs API Key FMP
**Problema:** El default provider es "yfinance" pero se tiene una API key de FMP.

**Impacto:** Se está pagando por FMP pero no se usa por defecto.

**Solución:** Cambiar `DEFAULT_FUNDAMENTALS_PROVIDER` de "yfinance" a "fmp" en `selection.py`.

### 3. Documentación Temporal Excesiva
**Problema:** 40+ archivos .md temporales en el root del proyecto (sesiones pasadas).

**Impacto:** Difícil mantener documentación consistente. Confusión sobre qué documentación es actual.

**Solución:** Archivar en carpeta `archive/` o consolidar en un archivo `SESSION_HISTORY.md`.

### 4. Código Muerto en Data Model
**Problema:** Algunos campos en data models nunca se usan o se calculan pero el resultado es siempre None.

**Ejemplo:** `rsi_weekly`, `rsi_monthly` ahora se calculan pero requieren datos de yfinance que pueden fallar.

**Solución:** Mejorar el manejo de errores y proporcionar fallbacks más robustos.

## Mejoras Potenciales

### 1. Usar FMP como Default Provider
Con la API key de FMP: `j60OPyze1KcvaD4p4BCjirpdE0OlzlNs1`

**Ventajas:**
- FMP tiene más datos que yfinance
- Datos más consistentes
- Screeners específicos
- Comparables sectoriales

**Cambio:**
```python
# En selection.py
DEFAULT_FUNDAMENTALS_PROVIDER = "fmp"  # Cambiar de "yfinance"
```

### 2. Registrar Finnhub en Factory
**Cambio:**
```python
# En factory.py
_PROVIDER_FACTORIES: Mapping[str, Callable[..., DataProvider]] = {
    "fmp": FMPFundamentalsProvider,
    "yfinance": YahooFinanceFundamentalsProvider,
    "finnhub": FinnhubFundamentalsProvider,  # Agregar esta línea
}
```

### 3. Consolidar Documentación Temporal
**Acción:**
- Crear carpeta `archive/`
- Mover archivos temporales a `archive/`
- Mantener solo documentación actual en root

### 4. Mejorar Integración SEC EDGAR
**Estado actual:** SEC EDGAR se usa pero no está integrado como un proveedor de datos formal.

**Mejora:** Considerar integrar SEC EDGAR como un proveedor complementario específico para datos regulatorios.

### 5. Agregar Tests de Integración para Proveedores
**Estado actual:** Hay tests unitarios pero pocos tests de integración entre componentes.

**Mejora:** Agregar tests que verifiquen:
- Finnhub funciona si se registra
- FMP con la API key proporcionada
- SEC EDGAR fallback funciona correctamente
- Fallback entre proveedores funciona

## Configuración Sugerida

Con la API key de FMP proporcionada, sugerir:

```toml
[data_providers.fundamentals]
provider = "fmp"  # Usar FMP como default

[data_providers.fundamentals]
api_key = "j60OPyze1KcvaD4p4BCjirpdE0OlzlNs1"
```

## Resumen de Prioridades

1. **Alta Prioridad:**
   - Cambiar default provider a FMP (usar la API key proporcionada)
   - Registrar Finnhub en factory (código ya existe, solo falta el registro)

2. **Media Prioridad:**
   - Consolidar documentación temporal
   - Mejorar tests de integración de proveedores

3. **Baja Prioridad:**
   - Integrar SEC EDGAR como proveedor formal
   - Limpiar código muerto en data models
