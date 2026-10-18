# Short-Term Momentum Trading Screener

| Ticker | Company | Score | RSI | Trend | RVOL | Flow | News | Momentum | Risk | Entry Target | Exit Target | Stop Loss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| AAP | Advance Auto Parts Inc. | 59 | 59.3 | n/a | n/a | n/a | neutral | +0.2% | 2.6% | $41.65 | $46.22 | $39.57 |
| BWIN | The Baldwin Insurance Group, In | 54 | 58.1 | n/a | n/a | n/a | neutral | +0.1% | 2.0% | $29.99 | $32.90 | $28.49 |
| ABBV | AbbVie Inc. | 53 | 72.3 | n/a | n/a | n/a | neutral | +0.3% | 1.3% | $269.36 | $293.98 | $255.89 |
| DHR | Danaher Corporation | 52 | 62.7 | n/a | n/a | n/a | neutral | +0.3% | 1.7% | $215.59 | $235.91 | $204.81 |
| AAPL | Apple Inc. | 51 | 62.1 | n/a | n/a | n/a | neutral | +0.2% | 1.2% | $324.18 | $353.76 | $307.97 |
| CI | The Cigna Group | 49 | 73.4 | n/a | n/a | n/a | neutral | +0.2% | 1.5% | $284.92 | $311.37 | $270.67 |
| NAT | Nordic American Tankers Limited | 46 | 47.8 | bearish | 0.84 | neutral | neutral | +0.4% | 2.7% | $7.17 | $7.98 | $6.81 |
| BLK | BlackRock, Inc. | 43 | 69.5 | bullish_strong | 1.98 | neutral | neutral | +0.1% | 1.5% | $1069.20 | $1168.41 | $1015.74 |
| IAM | Iambic Therapeutics, Inc. Common Stock | 0 | n/a | n/a | n/a | n/a | neutral | +25.9% | n/a | $22.62 | $27.61 | $21.49 |
| ISSC | Innovative Solutions and Suppor | 0 | n/a | n/a | n/a | n/a | neutral | n/a | n/a | $23.54 | $25.52 | $22.36 |

## Criterio de clasificación
- STRONG_OPPORTUNITY: score >= 85
- OPPORTUNITY: score >= 70
- WATCH: score >= 50
- LOW_OPPORTUNITY: score < 50

## Niveles de Trading
- **Entry Target**: Precio único con el que vale la pena comprar (disciplina de entrada)
- **Exit Target**: Precio con el que debe vender si se alcanza durante el día (profit-taking)

## Señales Clave para Trading
- **RSI, Trend, RVOL y Flow**: confirmación técnica del movimiento actual
- **News**: sentimiento de noticias recientes asociadas al ticker
- **Momentum**: dirección reciente del precio; **Risk**: volatilidad observada

## Análisis de IA
BLK - BlackRock: precio por encima de la banda superior de Bollinger, RSI ~69, RVOL≈2, bid/ask≈1, momentum ligeramente positivo → riesgo de pico y extensión.  
NAT - Nordic American Tankers: precio entre bandas, RSI~48, RVOL<1, bid/ask≈1, momentum positivo pero volumen débil → falta de confirmación.  
Otros tickers carecen de datos de EMA, Bollinger, RVOL y bid/ask, lo que reduce la confiabilidad del setup.

## Decisión final
- **Empresa principal:** N/A - Ninguna  
- **Acción concreta:** NO OPERAR  
- **Entrada:** $N/A  
- **Salida:** $N/A  
- **Stop Loss:** $N/A  
- **Capital:** 0% ($0)  
- **Qué hacer ahora:** Esperar a que aparezcan señales de volumen real (RVOL>2) y flujo comprador (Bid/Ask>1) con un setup técnico sano antes de considerar cualquier posición.  
- **Argumento final:** Ningún candidato muestra simultáneamente momentum positivo, volumen confirmado y flujo de órdenes alcista; los pocos con datos disponibles están ya extendidos o presentan volumen insuficiente.  
- **Riesgo principal:** Falta de confirmación de volumen y flujo, lo que aumenta la probabilidad de falsos rompimientos y reversiones rápidas.