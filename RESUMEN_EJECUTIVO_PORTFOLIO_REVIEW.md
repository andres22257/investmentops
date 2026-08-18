# Resumen Ejecutivo en Portfolio Review

## Objetivo

Agregar un resumen ejecutivo al inicio del portfolio-review que liste claramente qué hacer con cada posición (MANTENER, VENDER, REDUCIR, etc.) con identificación visual rápida.

## Implementación

### 1. Almacenar Recomendaciones durante el Análisis ✅

**Archivo:** `investmentops/core/orchestrator.py` - `review_portfolio()`

**Cambio:**
```python
# NEW: Store recommendations for executive summary
position_recommendations: list[dict[str, str]] = []

for position in portfolio.positions:
    # ... análisis de la posición ...
    
    # NEW: Store recommendation for executive summary
    position_recommendations.append({
        "ticker": ticker,
        "status": status,
        "confidence": confidence,
        "action": action,
        "position_weight": f"{position_weight:.1f}%",
    })
```

**Resultado:** Cada recomendación se almacena para el resumen ejecutivo.

---

### 2. Agregar Sección de Acciones Inmediatas ✅

**Cambio:**
```python
# NEW: Add immediate actions summary
lines.append("## Acciones Inmediatas a Tomar")
lines.append("")
lines.append("*Resumen de qué hacer con cada posición (priorizado por urgencia)*")
lines.append("")

# Sort by urgency: VENDER COMPLETAMENTE > VENDER PARCIALMENTE > REDUCIR > REVISAR > MANTENER
urgency_order = {
    "VENDER COMPLETAMENTE": 0,
    "VENDER PARCIALMENTE": 1,
    "REDUCIR": 2,
    "REVISAR": 3,
    "MANTENER": 4,
}

sorted_recommendations = sorted(
    position_recommendations,
    key=lambda x: urgency_order.get(x["status"], 99)
)

for rec in sorted_recommendations:
    ticker = rec["ticker"]
    status = rec["status"]
    confidence = rec["confidence"]
    action = rec["action"]
    weight = rec["position_weight"]
    
    # Add emoji for quick visual identification
    emoji = ""
    if status == "VENDER COMPLETAMENTE":
        emoji = "🔴"
    elif status == "VENDER PARCIALMENTE":
        emoji = "🟠"
    elif status == "REDUCIR":
        emoji = "🟡"
    elif status == "REVISAR":
        emoji = "🟡"
    elif status == "MANTENER":
        emoji = "🟢"
    
    lines.append(f"### {emoji} {ticker} - {status}")
    lines.append("")
    lines.append(f"**Peso en portafolio:** {weight}")
    lines.append(f"**Confianza:** {confidence}")
    lines.append(f"**Acción:** {action}")
    lines.append("")

lines.append("---")
lines.append("")
```

**Resultado:** Resumen ejecutivo con acciones inmediatas, ordenadas por urgencia, con emojis visuales.

---

## Características del Resumen Ejecutivo

### 1. Orden por Urgencia
Las posiciones se ordenan de más urgente a menos urgente:
1. 🔴 VENDER COMPLETAMENTE (más urgente)
2. 🟠 VENDER PARCIALMENTE
3. 🟡 REDUCIR
4. 🟡 REVISAR
5. 🟢 MANTENER (menos urgente)

### 2. Identificación Visual con Emojis
- 🔴 VENDER COMPLETAMENTE: Rojo (urgencia máxima)
- 🟠 VENDER PARCIALMENTE: Naranja (urgencia alta)
- 🟡 REDUCIR/REVISAR: Amarillo (urgencia media)
- 🟢 MANTENER: Verde (sin urgencia)

### 3. Información Clave por Posición
- Ticker y estado
- Peso en portafolio
- Nivel de confianza
- Acción específica a tomar

### 4. Formato Claro y Directo
- Título: "Acciones Inmediatas a Tomar"
- Subtítulo: "Resumen de qué hacer con cada posición (priorizado por urgencia)"
- Cada posición en su propia sección con emojis
- Separador visual "---" al final

---

## Test Unitario Verificado

**test_portfolio_review_improvements.py:** ✅
- Resumen de acciones inmediatas: OK
- Emojis de identificación visual: OK

---

## Resultado Esperado

El portfolio-review ahora tiene:
- ✅ Resumen ejecutivo de acciones inmediatas al inicio
- ✅ Orden por urgencia (VENDER COMPLETAMENTE > VENDER PARCIALMENTE > REDUCIR > REVISAR > MANTENER)
- ✅ Emojis de identificación visual (🔴, 🟠, 🟡, 🟢)
- ✅ Información clave por posición (ticker, peso, confianza, acción)
- ✅ Formato claro y directo para entender rápidamente qué hacer

**Beneficio clave:** El usuario puede ver de un vistazo qué hacer con cada posición, sin tener que leer todo el reporte detallado. El resumen ejecutivo prioriza las acciones más urgentes para evitar perder dinero.