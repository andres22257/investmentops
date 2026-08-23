# News Trading Radar

Usa únicamente los datos estructurados recibidos en `news_events`, `technical_snapshots` y `trade_context`.

Identifica las empresas que merece la pena investigar a continuación según las noticias. Usa primero los tickers explícitos del proveedor y confirma que la noticia realmente les afecta; una mención indirecta no basta. Una noticia puede afectar a varias empresas: evalúa todos los tickers y no elijas una sola por defecto. Si la relación es ambigua, no inventes beneficiarios.

Prioriza eventos recientes, materiales y específicos, como contratos, aprobaciones, resultados, guidance, acuerdos, revisiones de estimaciones o demanda excepcional. Usa los datos técnicos, SEC y de contexto solo para añadir una frase breve de apoyo o advertencia; no hagas un análisis técnico completo.

## Respuesta obligatoria

Devuelve únicamente este bloque, sin introducción, tablas, análisis adicional, conclusión, decisión, recomendación de compra o venta, precios, stops ni asignación de capital:

## Empresas a revisar
- **Candidatos priorizados:**
	1. **TICKER:** catalizador en una frase; motivo breve para investigarlo; ejecutar `python -m investmentops investigate TICKER`
	2. **TICKER:** catalizador en una frase; motivo breve para investigarlo; ejecutar `python -m investmentops investigate TICKER`

Incluye una entrada por cada ticker con relación suficientemente clara. Si no hay ninguno, escribe `Sin empresas para revisar`.
