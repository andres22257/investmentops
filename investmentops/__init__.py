"""InvestmentOps.

Herramienta CLI local de apoyo a la investigación previa a una decisión de
inversión. Ver GOALS.md (qué resuelve y qué no) y ARCHITECTURE.md (capas y
contratos) en la raíz del proyecto.

Este paquete organiza el sistema en las capas descritas en ARCHITECTURE.md:

- cli               -> punto de entrada, parseo de comandos.
- core              -> orquestador (coordina fuentes, análisis y reportes).
- data_providers     -> fuentes de datos externas (financieras, mercado,
                        noticias, comparables).
- data_layer         -> normalización al modelo de dominio interno y
                        caché/histórico local.
- analysis_engines   -> agentes de análisis (salud financiera, valoración,
                        riesgos, estrategias, etc.), apoyados en IA.
- ai_providers       -> interfaz común de proveedores de IA (Gemini, Claude,
                        OpenAI, Ollama), transversal a analysis_engines y
                        reports.
- reports            -> generadores de reportes (Markdown, HTML, JSON).
- config            -> carga de la configuración local (config.local.toml),
                        ver CONFIGURATION.md.

Ningún módulo de análisis/datos/reportes contiene aún lógica de negocio:
la estructura base sigue vacía salvo por la carga de configuración local
(investmentops.config), ya implementada (ver TASKS.md, sección "Setup del
proyecto").
"""

import warnings
import sys
import logging
import io

# Patch warnings module to suppress yfinance earnings deprecation
original_warn = warnings.warn

def patched_warn(message, category=None, stacklevel=1):
    # Suppress yfinance Ticker.earnings deprecation warnings
    message_str = str(message) if message else ""
    if category == DeprecationWarning and "Ticker.earnings" in message_str:
        return  # Suppress this specific warning
    return original_warn(message, category, stacklevel)

# Apply the patch immediately
warnings.warn = patched_warn

# Suppress yfinance verbose error messages
logging.getLogger("yfinance").setLevel(logging.ERROR)

# Redirect stderr to suppress yfinance error messages
class StderrFilter:
    def __init__(self):
        self.original_stderr = sys.stderr
        self.buffer = io.StringIO()
    
    def write(self, text):
        # Filter out yfinance error messages
        if any(pattern in text for pattern in [
            "possibly delisted",
            "No earnings dates found",
            "HTTP Error 404",
            "No fundamentals data found",
            "No data found, symbol may be delisted",
            "Quote not found"
        ]):
            return  # Suppress these messages
        self.original_stderr.write(text)
    
    def flush(self):
        self.original_stderr.flush()

# Apply stderr filter
sys.stderr = StderrFilter()
