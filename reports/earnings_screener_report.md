# Earnings Screener

| Ticker | Company | Earnings | Days | Score | EPS Beat Rate | Revenue Beat Rate | Avg Next Day | Positive Rate | Revenue Growth | Momentum | Risk | Entry Target | Exit Target |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| AS | Amer Sports, Inc. | 2026-08-18 | 3 | 58 | 100% | n/a | -0.0% | 48% | -7.4% | -0.4% | 3.1% | $29.67 | $36.10 |
| HSAI | Hesai Group | 2026-08-18 | 3 | 47 | 67% | n/a | -0.0% | 47% | -32.0% | +0.5% | 4.3% | $15.76 | $20.03 |
| HD | Home Depot, Inc. (The) | 2026-08-18 | 3 | 46 | 50% | n/a | -0.0% | 47% | +9.3% | +0.1% | 1.3% | $301.57 | $371.86 |
| WOLF | Wolfspeed, Inc. | 2026-08-19 | 4 | 28 | 67% | n/a | +0.5% | 47% | -10.9% | -0.3% | 9.1% | $26.20 | $35.03 |
| LOW | Lowe's Companies, Inc. | 2026-08-19 | 4 | 57 | 100% | n/a | -0.0% | 48% | +12.1% | +0.1% | 1.2% | $201.07 | $239.96 |
| VIK | Viking Holdings Ltd | 2026-08-19 | 4 | 40 | 50% | n/a | +0.2% | 49% | -38.9% | -0.0% | 1.6% | $86.89 | $107.79 |
| WMT | Walmart Inc. | 2026-08-20 | 5 | 50 | 75% | n/a | +0.1% | 52% | -6.8% | +0.1% | 1.3% | $102.58 | $126.80 |
| BABA | Alibaba Group Holding Limited | 2026-08-20 | 5 | 24 | 0% | n/a | +0.1% | 42% | -14.6% | +1.3% | 3.6% | $107.83 | $136.05 |
| PDD | PDD Holdings Inc. | 2026-08-25 | 10 | 39 | 50% | n/a | -0.1% | 47% | -14.3% | +0.3% | 1.8% | $75.11 | $93.17 |
| CRM | Salesforce, Inc. | 2026-08-26 | 11 | 67 | 100% | n/a | -0.0% | 48% | -0.6% | +0.0% | 1.7% | $179.78 | $215.55 |
| NVDA | NVIDIA Corporation | 2026-08-26 | 11 | 61 | 100% | n/a | +0.1% | 52% | +19.8% | -0.0% | 1.9% | $205.92 | $247.68 |
| STDN | Standard Nuclear, Inc. | 2026-08-26 | 11 | 40 | n/a | n/a | +0.9% | 43% | +57.1% | +0.9% | 10.3% | $10.88 | $14.72 |
| IREN | IREN LIMITED | 2026-08-27 | 12 | 29 | 50% | n/a | +0.6% | 47% | -21.6% | +2.9% | 6.8% | $37.26 | $49.22 |
| SNOW | Snowflake Inc. | 2026-09-02 | 18 | 54 | 100% | n/a | +0.3% | 52% | +8.3% | +0.5% | 4.2% | $294.95 | $364.08 |
| AEO | American Eagle Outfitters, Inc. | 2026-09-02 | 18 | 41 | 75% | n/a | +0.2% | 50% | -34.0% | +1.4% | 7.7% | $13.55 | $17.93 |
| AVGO | Broadcom Inc. | 2026-09-02 | 18 | 55 | 100% | n/a | +0.1% | 52% | +14.9% | +0.4% | 3.0% | $355.90 | $432.29 |
| DELL | Dell Technologies Inc. | 2026-09-03 | 19 | 71 | 100% | n/a | +0.6% | 53% | +31.3% | -0.2% | 2.4% | $446.51 | $544.26 |
| ASAN | Asana, Inc. | 2026-09-03 | 19 | 55 | 100% | n/a | -0.1% | 46% | -0.2% | +0.1% | 2.9% | $8.29 | $10.02 |
| PATH | UiPath, Inc. | 2026-09-03 | 19 | 41 | 75% | n/a | +0.2% | 50% | -13.0% | +0.4% | 2.9% | $14.04 | $17.68 |
| CPRT | Copart, Inc. | 2026-09-03 | 19 | 46 | 75% | n/a | -0.1% | 47% | +10.3% | -0.2% | 1.4% | $28.06 | $34.67 |

## Criterio de clasificación
- STRONG_OPPORTUNITY: score >= 80
- OPPORTUNITY: score >= 65
- WATCH: score >= 45
- LOW_OPPORTUNITY: score < 45

## Precios Recomendados
- **Entry Target**: Precio único con el que vale la pena comprar (disciplina de entrada)
- **Exit Target**: Precio con el que debe vender si se alcanza durante el día (profit-taking)

## Métricas Clave para Trading
- **Avg Next**: Promedio de movimiento al día siguiente a earnings
- **Median Next**: Mediana de movimiento (más robusta que promedio)
- **Best/Worst**: Mejor y peor movimiento histórico
- **Obs**: Número de observaciones históricas (más alto = más confiable)
- **Pos Rate**: % de veces que el movimiento fue positivo

## Análisis de IA
1. **Decisión principal**: ESPERAR. No comprar nada en este ciclo de earnings.

2. **Por qué**:  
- CRM tiene el score más alto (66.78) y 100% de EPS beats, pero su reacción post-earnings es negativa: Avg Next Day -0.05%, Pos Rate 48.4%, mediana -0.05%. No cumple el criterio de reacción positiva consistente.  
- AS tiene 100% de EPS beat con 4 observaciones, pero también reacción promedio negativa (Avg Next Day -0.03%, Pos Rate 48.4%).  
- WMT es el único con Pos Rate >50% (52%), pero su score es 50.22 y el movimiento esperado es mínimo (Avg Next Day +0.07%).  
- HSAI y WOLF tienen muestras de solo 3 observaciones y beats inconsistentes. BABA tiene 0% de EPS beats y se descarta.  
- No hay datos de Revenue Beat en ningún candidato.

3. **Plan de acción específico**:  
- **No comprar** nada hoy.  
- **Conservar los $764.77 en efectivo**.  
- **Mantener KGC** sin promediar: no hay datos de earnings para KGC en este screener.  
- Si quieres operar el evento, la única vía sería CRM, pero solo si corrige hacia su entrada sugerida ($179.78) y el patrón de reacción histórica mejora. Hasta entonces, no hay setup ejecutable.

4. **Nivel de confianza**: 7/10.  
Los datos son suficientes para descartar compras, pero hay señales contradictorias (buen beat rate vs. reacción negativa) y falta información de revenue.

5. **Qué tendría que pasar para cambiar mi recomendación**:  
- Que aparezca un candidato con score ≥65, al menos 4 observaciones históricas, EPS Beat Rate >60%, Pos Rate >50% y Avg/Median Next Day positivos.  
- O que CRM (o AS) muestre un patrón histórico más positivo después de los próximos earnings.  
- Mientras eso no ocurra, **ESPERAR - Mejor oportunidad: CRM con score 66.78 pero reacción post-earnings negativa (Avg Next Day -0.05%, Pos Rate 48.4%)**.