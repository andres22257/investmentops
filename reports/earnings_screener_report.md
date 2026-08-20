# Earnings Screener

| Ticker | Company | Earnings | Days | Score | EPS Beat Rate | Revenue Beat Rate | Avg Next Day | Median Next Day | Best Next Day | Worst Next Day | Positive Rate | Obs | Revenue Growth | Momentum | Risk | Entry Target | Exit Target |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| WMT | Walmart Inc. | 2026-08-20 | 0 | 51 | 75% | n/a | +0.1% | +0.0% | +6.5% | -7.3% | 51% | 4 | -6.8% | -0.0% | 1.2% | $101.72 | $125.73 |
| BABA | Alibaba Group Holding Limited | 2026-08-20 | 0 | 33 | 0% | n/a | +0.1% | -0.3% | +12.9% | -8.4% | 43% | 4 | -14.6% | +1.5% | 3.7% | $112.24 | $141.79 |
| AEG | Aegon Ltd. New York Registry Sh | 2026-08-20 | 0 | 65 | n/a | n/a | +0.1% | +0.1% | +7.6% | -8.6% | 54% | 0 | +37.6% | +0.2% | 1.8% | $8.22 | $10.21 |
| PDD | PDD Holdings Inc. | 2026-08-24 | 4 | 42 | 50% | n/a | -0.1% | -0.1% | +8.2% | -10.4% | 48% | 4 | -14.3% | +0.5% | 1.8% | $79.90 | $99.22 |
| GFI | Gold Fields Limited | 2026-08-25 | 5 | 62 | n/a | n/a | +0.2% | +0.1% | +10.7% | -14.5% | 51% | 0 | +68.2% | +1.2% | 2.8% | $38.48 | $48.62 |
| CRM | Salesforce, Inc. | 2026-08-26 | 6 | 62 | 100% | n/a | -0.0% | -0.1% | +9.7% | -8.7% | 48% | 4 | -0.6% | -0.1% | 1.8% | $188.45 | $226.29 |
| NVDA | NVIDIA Corporation | 2026-08-26 | 6 | 62 | 100% | n/a | +0.1% | +0.1% | +7.9% | -6.2% | 51% | 4 | +19.8% | +0.2% | 1.9% | $199.07 | $239.32 |
| KSS | Kohl's Corporation | 2026-08-26 | 6 | 47 | 100% | n/a | +0.3% | -0.1% | +42.5% | -9.7% | 48% | 4 | -38.8% | +0.8% | 5.5% | $16.69 | $20.81 |
| HMY | Harmony Gold Mining Company Lim | 2026-08-27 | 7 | 55 | n/a | n/a | +0.2% | +0.1% | +12.9% | -14.0% | 50% | 0 | +nan% | +0.7% | 4.8% | $18.17 | $23.33 |
| DELL | Dell Technologies Inc. | 2026-09-01 | 12 | 71 | 100% | n/a | +0.6% | +0.2% | +32.8% | -9.8% | 53% | 4 | +31.3% | +0.6% | 2.6% | $397.81 | $486.36 |
| CRDO | Credo Technology Group Holding  | 2026-09-01 | 12 | 50 | 100% | n/a | +0.5% | +0.4% | +18.7% | -14.8% | 53% | 4 | +7.4% | +1.2% | 3.9% | $211.01 | $261.57 |
| SNOW | Snowflake Inc. | 2026-09-02 | 13 | 50 | 100% | n/a | +0.3% | +0.1% | +36.5% | -11.8% | 52% | 4 | +8.3% | +0.7% | 4.1% | $291.56 | $360.03 |
| AVGO | Broadcom Inc. | 2026-09-02 | 13 | 56 | 100% | n/a | +0.1% | +0.1% | +11.1% | -12.6% | 52% | 4 | +14.9% | +0.5% | 3.0% | $328.48 | $398.73 |
| PATH | UiPath, Inc. | 2026-09-03 | 14 | 43 | 75% | n/a | +0.2% | +0.0% | +24.4% | -11.1% | 50% | 4 | -13.0% | +0.6% | 3.2% | $13.80 | $17.45 |
| CPB | The Campbell's Company | 2026-09-03 | 14 | 37 | 75% | n/a | -0.1% | -0.1% | +7.2% | -7.1% | 48% | 4 | -7.7% | -0.0% | 2.3% | $20.98 | $26.14 |
| AI | C3.ai, Inc. | 2026-09-09 | 20 | 38 | 50% | n/a | -0.1% | -0.1% | +14.8% | -18.5% | 48% | 4 | -3.1% | +0.2% | 2.8% | $9.11 | $11.40 |
| ADBE | Adobe Inc. | 2026-09-10 | 21 | 45 | 100% | n/a | -0.1% | -0.0% | +7.4% | -7.6% | 50% | 4 | +3.4% | -0.1% | 1.5% | $249.86 | $299.61 |
| ORCL | Oracle Corporation | 2026-09-10 | 21 | 49 | 75% | n/a | -0.1% | -0.6% | +35.9% | -10.8% | 44% | 4 | +11.6% | +0.9% | 7.3% | $121.03 | $158.06 |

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
ESPERAR - NO HAY OPORTUNIDADES SUFICIENTEMENTE FORTES | Mejor oportunidad: DELL con score 70.67 pero observations <8, revenue beat rate missing, avg next day return <2%, pos rate <60%