"""Extracción de datos de earnings históricos desde SEC EDGAR para mejorar Revenue Beat Rate."""

def extract_earnings_from_10q_10k_text(filing_text: str, form_type: str = "10-Q") -> dict[str, any]:
    """
    Extrae datos de EPS y Revenue de un 10-Q o 10-K filing.
    
    Returns: {
        'filing_date': date,
        'period_end': date,
        'eps': float or None,
        'revenue': float or None,
        'eps_per_share': float or None,
        'quarterly': bool  # True si es 10-Q, False si es 10-K
    }
    """
    if not filing_text:
        return {}
    
    import re
    from datetime import datetime
    
    # Normalizar el texto
    text_lower = filing_text.lower()
    
    # Buscar fechas importantes
    # Formato: "For the Quarter Ended March 31, 2024" o similar
    period_pattern = r'(?:for the|for|three months|six months|nine months|twelve months|year)\s+ended?\s+([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})'
    period_matches = re.findall(period_pattern, text_lower, re.IGNORECASE)
    
    # Buscar datos financieros
    # En los estados consolidados se ven líneas como:
    # "Net revenues" o "Total revenues": XXXX,XXX (en miles o en unidades)
    
    # Estrategia: buscar en tablas HTML o en paréntesis los valores numéricos
    # Buscar "in thousands" o "in millions" para entender la escala
    
    scale_factor = 1
    if 'in thousands' in text_lower:
        scale_factor = 1000
    elif 'in millions' in text_lower:
        scale_factor = 1_000_000
    
    # Buscar Revenue/Net Revenues
    revenue = None
    revenue_patterns = [
        r'(?:net\s+revenues?|total\s+revenues?)\s*(?:for\s+the\s+(?:three|six|nine|twelve)\s+months?|for\s+the\s+year).*?(?:\$|USD)?\s*([\d,\.]+)',
        r'(?:consolidated\s+)?(?:net\s+revenues?|total\s+revenues?)\s*[:\-=]?\s*(?:\$|USD)?\s*([\d,\.]+)',
    ]
    
    for pattern in revenue_patterns:
        matches = re.findall(pattern, filing_text, re.IGNORECASE | re.DOTALL)
        if matches:
            try:
                # Tomar el primer match (mayor confianza)
                val_str = matches[0].replace(',', '')
                revenue = float(val_str) * scale_factor
                break
            except (ValueError, IndexError):
                continue
    
    # Buscar Net Income
    net_income = None
    net_income_patterns = [
        r'(?:net\s+income|net income.*?attributable.*?shareholders)'
        r'[:\-=]?\s*(?:\$|USD)?\s*([\d,\.]+)',
    ]
    
    for pattern in net_income_patterns:
        matches = re.findall(pattern, filing_text, re.IGNORECASE)
        if matches:
            try:
                val_str = matches[0].replace(',', '')
                net_income = float(val_str) * scale_factor
                break
            except (ValueError, IndexError):
                continue
    
    # Buscar Diluted EPS (Earnings Per Share)
    eps = None
    eps_patterns = [
        r'(?:diluted|basic)?\s+earnings\s+per\s+(?:share|unit).*?(?:\$|USD)?\s*([\d\.\-]+)',
        r'(?:diluted|basic)?\s+eps[:\-=]?\s*(?:\$|USD)?\s*([\d\.\-]+)',
    ]
    
    for pattern in eps_patterns:
        matches = re.findall(pattern, filing_text, re.IGNORECASE)
        if matches:
            try:
                eps = float(matches[0])
                break
            except (ValueError, IndexError):
                continue
    
    # Buscar shares outstanding para calcular EPS si no está disponible
    shares_pattern = r'(?:weighted.{0,50})?(?:average|outstanding).*?shares.*?(?:basic|diluted)?\s*[:\-=]?\s*([\d,\.]+)'
    shares_matches = re.findall(shares_pattern, filing_text, re.IGNORECASE)
    
    if net_income and not eps and shares_matches:
        try:
            shares_str = shares_matches[0].replace(',', '')
            shares = float(shares_str)
            if shares > 0:
                # net_income already in actual dollars, shares typically in millions
                eps = (net_income / (shares * 1_000_000))
        except (ValueError, IndexError):
            pass
    
    return {
        'period_matches': period_matches,
        'revenue': revenue,
        'net_income': net_income,
        'eps': eps,
        'scale_factor': scale_factor,
    }


def fetch_historical_earnings_from_sec(ticker: str, limit: int = 8) -> list[dict]:
    """
    Obtiene hasta `limit` filings 10-Q/10-K de SEC EDGAR y extrae earnings data.
    
    Returns una lista de dicts ordenada cronológicamente (más antigua primero)
    con: {
        'filing_date': date,
        'form': '10-Q' or '10-K',
        'period_end': date,
        'eps': float or None,
        'revenue': float or None,
        'extraction_confidence': 'high'|'medium'|'low'
    }
    """
    import importlib
    
    # Importar dinámicamente para no quebrar si no está disponible
    try:
        sec_module = importlib.import_module('investmentops.sec_edgar')
        fetch_filings_metadata = getattr(sec_module, 'fetch_filings_metadata', None)
        download_filing_text = getattr(sec_module, 'download_filing_text', None)
        
        if not (fetch_filings_metadata and download_filing_text):
            return []
    except (ImportError, AttributeError):
        return []
    
    # Obtener metadatos de filings
    filings = fetch_filings_metadata(ticker, limit=limit)
    if not filings:
        return []
    
    # Filtrar solo 10-Q y 10-K
    relevant_forms = [f for f in filings if f.get('form') in ('10-Q', '10-K')]
    if not relevant_forms:
        return []
    
    results = []
    
    for filing in relevant_forms:
        href = filing.get('filing_href')
        if not href:
            continue
        
        # Descargar el texto del filing
        text = download_filing_text(href)
        if not text:
            continue
        
        # Extraer earnings data
        form_type = filing.get('form') or '10-Q'
        extracted = extract_earnings_from_10q_10k_text(text, form_type=form_type)
        
        if not extracted or (extracted.get('eps') is None and extracted.get('revenue') is None):
            continue
        
        filing_date_str = filing.get('filing_date')
        filing_date = None
        if filing_date_str:
            try:
                from datetime import datetime
                if isinstance(filing_date_str, str):
                    filing_date = datetime.strptime(filing_date_str, '%Y-%m-%d').date()
                else:
                    filing_date = filing_date_str
            except:
                pass
        
        # Determinar confianza de extracción
        confidence = 'low'
        if extracted.get('eps') is not None and extracted.get('revenue') is not None:
            confidence = 'high'
        elif extracted.get('eps') is not None or extracted.get('revenue') is not None:
            confidence = 'medium'
        
        results.append({
            'filing_date': filing_date,
            'form': form_type,
            'period_matches': extracted.get('period_matches', []),
            'eps': extracted.get('eps'),
            'revenue': extracted.get('revenue'),
            'net_income': extracted.get('net_income'),
            'extraction_confidence': confidence,
            'filing_href': href,
        })
    
    # Ordenar por filing_date (más antigua primero); None al final.
    results.sort(
        key=lambda x: str(x['filing_date'])
        if x['filing_date'] is not None
        else '9999-12-31'
    )
    
    return results
