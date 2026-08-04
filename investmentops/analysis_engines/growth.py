"""Agente de estrategia: Growth investing — invocación al proveedor de IA
y parseo de su respuesta al resultado estructurado del agente.

Cubre dos tareas de TASKS.md, Fase 6, "Motores de análisis por estrategia":

- "Implementar la invocación al proveedor de IA configurado para el
  agente 'growth', enviando los datos normalizados ya existentes junto
  con el prompt." (ya completada, ver PROGRESS.md).
- "Implementar el parseo de la respuesta del modelo al resultado
  estructurado del agente 'growth' (hallazgos, procedencia de IA,
  dejando explícito que es una lectura desde un marco particular, no un
  veredicto)." (ya completada, ver PROGRESS.md).

Sobre el mapeo de datos ya fijado en
`investmentops/analysis_engines/STRATEGY_DATA_MAPPING.md`: este agente
reutiliza, sin recalcularlo, el resultado ya producido por
`investmentops.analysis_engines.trends.assemble_trend_analysis` (Fase 3)
— `revenue_trend`, `net_income_trend` (tendencia agregada) y
`revenue_growth_by_period`, `net_income_growth_by_period` (variación por
periodo) — como único contexto enviado al modelo de lenguaje. No
introduce ningún cálculo nuevo.

`invoke_growth_agent` sigue exactamente el mismo patrón ya usado por
`investmentops.analysis_engines.value.invoke_value_agent`.

## Parseo de la respuesta a `AnalysisResult` (`parse_growth_response`)

Traduce un `AIProviderResponse` (más el `TrendAnalysisResult` ya
calculado, el mismo que se envió al proveedor de IA) a la estructura
común `AnalysisResult` definida en
`investmentops.analysis_engines.contracts`, mismo criterio ya aplicado
por `parse_value_response` (Fase 6, "value") y
`parse_financial_health_response`/`parse_valuation_response` (Fase 1).

`FRAMEWORK_LIMITATION` se declara siempre (no depende de ningún caso
degenerado de los datos), mismo criterio ya usado por
`value.FRAMEWORK_LIMITATION`.

## Función de conveniencia `analyze_growth`

Encadena `assemble_trend_analysis` (si no se pasa ya calculado) →
`invoke_growth_agent` → `parse_growth_response`, mismo criterio ya
aplicado por `analyze_value`/`analyze_financial_health`/`analyze_valuation`.
No traduce las excepciones de las funciones que invoca (`PromptError`,
`AgentProviderSelectionError`, `AIProviderError`) a
`AnalysisEngineError`: esa decisión de integración corresponde al
"Orquestador" (ver TASKS.md, Fase 6, "Orquestador"), no a esta tarea.

Fuera de alcance de este módulo:
- El contenido del prompt en sí (vive en `prompts/growth.md`, fuera del
  código Python, ver `prompts/README.md`).
- El cálculo de `TrendAnalysisResult`: ya implementado en Fase 3
  (`investmentops.analysis_engines.trends.assemble_trend_analysis`),
  reutilizado tal cual, sin modificaciones ni duplicación.
- Registrar este agente en el orquestador e incorporar su resultado al
  `ResearchResult`: tarea separada y posterior (ver TASKS.md, Fase 6,
  "Orquestador").
"""

from __future__ import annotations

from typing import Any

from investmentops.ai_providers import (
    AIProviderResponse,
    build_ai_provider,
    resolve_agent_provider,
)
from investmentops.analysis_engines.contracts import AnalysisProvenance, AnalysisResult
from investmentops.analysis_engines.data_context import build_analysis_context
from investmentops.analysis_engines.prompts import load_prompt
from investmentops.analysis_engines.trends import TrendAnalysisResult, assemble_trend_analysis
from investmentops.config import load_config
from investmentops.data_layer.financial_statement_series import (
    FinancialStatementSeries,
)

#: Identificador de este agente, usado tanto para localizar su archivo de
#: prompt (`prompts/growth.md`, ver `prompts/README.md`) como para
#: resolver su proveedor de IA configurado (`config.local.toml`, sección
#: `[agents]`, ver CONFIGURATION.md) y como `AnalysisResult.analysis_id`.
AGENT_ID = "growth"

#: Limitación explícita que declara que esta interpretación corresponde
#: únicamente al marco de growth investing: una lectura particular de la
#: evolución en el tiempo ya calculada, no una evaluación general de la
#: empresa ni un veredicto de inversión. Se declara siempre en
#: `AnalysisResult.limitations`, mismo criterio ya usado por
#: `value.FRAMEWORK_LIMITATION`.
FRAMEWORK_LIMITATION = (
    "Esta interpretación corresponde exclusivamente al marco de growth "
    "investing: es una lectura particular de la evolución de ingresos y "
    "beneficios ya calculada, no una evaluación general de la empresa, "
    "ni un veredicto de inversión, ni equivalente a otras lecturas por "
    "estrategia (ej. value, calidad)."
)


def invoke_growth_agent(
    trend_result: TrendAnalysisResult,
    *,
    config: dict[str, Any] | None = None,
) -> AIProviderResponse:
    """Invoca al proveedor de IA configurado para el agente de estrategia 'growth'.

    Combina el prompt del agente (`prompts/growth.md`), el
    proveedor/modelo resuelto para ``"growth"`` según `config.local.toml`,
    y el resultado ya calculado de forma determinística por
    `assemble_trend_analysis` (nunca recalculado aquí), para obtener una
    interpretación del modelo de lenguaje desde el marco de growth
    investing.

    Parameters
    ----------
    trend_result:
        El `TrendAnalysisResult` ya producido por
        `investmentops.analysis_engines.trends.assemble_trend_analysis`
        para la serie histórica de la empresa.
    config:
        Configuración ya cargada. Útil para pruebas. Si no se indica, se
        llama a `load_config()`.

    Returns
    -------
    AIProviderResponse
        La respuesta cruda del proveedor de IA. No se parsea aquí (ver
        `parse_growth_response`).

    Raises
    ------
    PromptError
        Si no se puede cargar `prompts/growth.md`.
    AgentProviderSelectionError
        Si no se puede resolver ningún proveedor de IA para el agente
        ``"growth"``.
    AIProviderError
        Si el proveedor resuelto no tiene una integración concreta
        implementada, si faltan credenciales, o si la invocación al
        modelo falla.
    ConfigError
        Si `config` no se indica y no se puede cargar
        `config.local.toml`.
    """
    cfg = config if config is not None else load_config()

    prompt = load_prompt(AGENT_ID)
    selection = resolve_agent_provider(AGENT_ID, cfg)
    provider = build_ai_provider(selection.provider, config=cfg)

    data = {
        "revenue_trend": trend_result.supporting_metrics.get("revenue_trend"),
        "net_income_trend": trend_result.supporting_metrics.get("net_income_trend"),
        "revenue_growth_by_period": trend_result.supporting_metrics.get(
            "revenue_growth_by_period"
        ),
        "net_income_growth_by_period": trend_result.supporting_metrics.get(
            "net_income_growth_by_period"
        ),
        "warnings": list(trend_result.limitations),
        "analysis_context": build_analysis_context(
            available_sections=(
                "financial_statement_series",
                "revenue_growth_by_period",
                "net_income_growth_by_period",
            ),
            missing_sections=("irregular_series_or_sparse_history",),
            notes=trend_result.limitations,
        ),
    }

    return provider.complete(prompt, data=data)


def parse_growth_response(
    response: AIProviderResponse,
    trend_result: TrendAnalysisResult,
) -> AnalysisResult:
    """Traduce la respuesta cruda del proveedor de IA a un `AnalysisResult`.

    Empaqueta el texto de interpretación del modelo (`response.content`)
    como el único hallazgo del agente, adjunta las mismas métricas ya
    calculadas de forma determinística por `assemble_trend_analysis`
    (nunca un valor nuevo derivado del texto del modelo), declara siempre
    `FRAMEWORK_LIMITATION` y construye la procedencia a partir de los
    metadatos que ya entrega el proveedor de IA.

    Returns
    -------
    AnalysisResult
        - `analysis_id`: siempre `AGENT_ID` (``"growth"``).
        - `findings`: `[response.content]`.
        - `supporting_metrics`: `{"revenue_trend": ...,
          "net_income_trend": ..., "revenue_growth_by_period": ...,
          "net_income_growth_by_period": ...}`.
        - `limitations`: `[FRAMEWORK_LIMITATION, *trend_result.limitations]`.
        - `provenance`: construida desde `response`.
    """
    findings = [response.content]
    supporting_metrics = {
        "revenue_trend": trend_result.supporting_metrics.get("revenue_trend"),
        "net_income_trend": trend_result.supporting_metrics.get("net_income_trend"),
        "revenue_growth_by_period": trend_result.supporting_metrics.get(
            "revenue_growth_by_period"
        ),
        "net_income_growth_by_period": trend_result.supporting_metrics.get(
            "net_income_growth_by_period"
        ),
    }
    limitations = [FRAMEWORK_LIMITATION, *trend_result.limitations]
    provenance = AnalysisProvenance(
        ai_provider=response.provider,
        ai_model=response.model,
        generated_at=response.generated_at,
    )

    return AnalysisResult(
        analysis_id=AGENT_ID,
        findings=findings,
        supporting_metrics=supporting_metrics,
        limitations=limitations,
        provenance=provenance,
    )


def analyze_growth(
    series: FinancialStatementSeries,
    trend_result: TrendAnalysisResult | None = None,
    *,
    config: dict[str, Any] | None = None,
) -> AnalysisResult:
    """Produce el `AnalysisResult` completo de la estrategia 'growth' para una empresa.

    Función de conveniencia que encadena, en orden,
    `assemble_trend_analysis` (solo si `trend_result` no se indica),
    `invoke_growth_agent` y `parse_growth_response`.

    Parameters
    ----------
    series:
        El `FinancialStatementSeries` normalizado de la empresa a
        analizar, usado para calcular `trend_result` si no se indica ya
        calculado.
    trend_result:
        `TrendAnalysisResult` ya calculado, si se quiere evitar
        recalcularlo. Si no se indica, se calcula aquí mismo con
        `assemble_trend_analysis(series)`.
    config:
        Configuración ya cargada, propagada a `invoke_growth_agent`.

    Returns
    -------
    AnalysisResult
        El resultado estructurado completo del agente de estrategia
        'growth'.
    """
    resolved_trend_result = (
        trend_result if trend_result is not None else assemble_trend_analysis(series)
    )
    response = invoke_growth_agent(resolved_trend_result, config=config)
    return parse_growth_response(response, resolved_trend_result)