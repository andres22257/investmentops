# Mejoras al Universo de Screeners

## Resumen

Se han agregado nuevos screeners de FMP y yfinance para maximizar el universo de oportunidades disponibles, complementando los screeners existentes de YahooQuery.

## Cambios Realizados

### 1. Nuevos Screeners de FMP (`investmentops/data_providers/fmp_screener.py`)

Se agregaron 13 nuevos screeners de FMP:

#### Screeners de Actividad
- `most_active` - Acciones más activas por volumen
- `day_gainers` - Acciones con mayor subida del día
- `day_losers` - Acciones con mayor caída del día
- `unusual_volume` - Acciones con volumen inusual
- `most_volatile` - Acciones más volátiles

#### Screeners de Market Cap
- `small_cap_gainers` - Small caps con ganancias
- `mid_cap_gainers` - Mid caps con ganancias
- `large_cap_gainers` - Large caps con ganancias

#### Screeners de Estilo
- `momentum` - Acciones con momentum fuerte
- `growth_tech` - Acciones tecnológicas en crecimiento
- `growth_stocks` - Acciones de crecimiento
- `value_stocks` - Acciones infravaloradas

#### Screeners de IPOs
- `recent_ipo` - Acciones recién listadas

#### Función Agregadora
- `all_screeners(limit_per_screener)` - Ejecuta todos los screeners y devuelve tickers únicos
- `get_comprehensive_universe(config, limit_per_screener)` - Función pública para obtener universo FMP

### 2. Nuevos Screeners de yfinance (`investmentops/data_providers/yfinance_screener.py`)

Se creó un nuevo módulo para screeners de yfinance como fallback:

- `get_yfinance_universe(limit_per_screener)` - Obtiene tickers de índices y sectores conocidos
- `get_combined_universe(config, limit_per_screener)` - Combina FMP + yfinance con fallback automático

### 3. Actualización del CLI (`investmentops/cli/__init__.py`)

Se actualizó `resolve_portfolio_universe()` para usar el pipeline de fallback:

1. **FMP (Principal)**: 13 nuevos screeners de mercado
2. **yfinance (Fallback)**: Índices por market cap y sectores conocidos
3. **YahooQuery (Fallback)**: Screeners adicionales (original)

## URLs de FMP

Los screeners de FMP usan el endpoint `/api/v3/`:
- `https://financialmodelingprep.com/api/v3/stock_market/actives`
- `https://financialmodelingprep.com/api/v3/stock_market/gainers`
- `https://financialmodelingprep.com/api/v3/stock_market/losers`
- `https://financialmodelingprep.com/api/v3/stock_market_unusual_volume`
- `https://financialmodelingprep.com/api/v3/stock_market/most_volatile`
- `https://financialmodelingprep.com/api/v3/gainers_small_cap`
- `https://financialmodelingprep.com/api/v3/gainers_mid_cap`
- `https://financialmodelingprep.com/api/v3/gainers_large_cap`
- `https://financialmodelingprep.com/api/v3/stock_market/momentum`
- `https://financialmodelingprep.com/api/v3/stock_market/growth_tech`
- `https://financialmodelingprep.com/api/v3/stock_market/growth`
- `https://financialmodelingprep.com/api/v3/stock_market/value`
- `https://financialmodelingprep.com/api/v3/ipo_calendar`

## Limitaciones

**FMP Rate Limiting**: Los screeners de mercado de FMP están limitados en el plan gratuito (status 429). El sistema tiene fallback automático a yfinance y YahooQuery.

## Pruebas

Se verificó que:
1. Los nuevos métodos de screener existen y tienen la firma correcta
2. La función `get_comprehensive_universe` funciona correctamente
3. El universo de yfinance devuelve tickers de sectores conocidos
4. El universo combinado (FMP + yfinance) funciona correctamente
5. La integración con CLI funciona correctamente

## Universo Resultante

El universo ahora incluye:
- **60+ tickers** de yfinance (6 sectores × 10 tickers principales)
- **Habilitado para FMP**: 13 screeners adicionales cuando se actualice a plan pago
- **Fallback a YahooQuery**: Screeners adicionales si yfinance falla

Esto representa una mejora significativa sobre el universo anterior que dependía únicamente de YahooQuery.
