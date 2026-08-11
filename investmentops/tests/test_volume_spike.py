"""Test para verificar si volume_spike funciona correctamente."""

import yfinance as yf
from investmentops.discovery import _volume_spike, _fetch_price_history

print("=== Test de volume_spike ===")

# Probar con algunos tickers del portafolio
tickers = ["BZ", "FICO", "INCY", "ARGX", "KGC"]

for ticker in tickers:
    print(f"\nProbando {ticker}:")
    
    try:
        # Obtener datos de 60 días
        df_60 = _fetch_price_history(ticker, days=60)
        
        if df_60 is None:
            print(f"  ❌ No se pudo obtener datos de precio")
            continue
        
        print(f"  ✅ Datos obtenidos: {len(df_60)} días")
        print(f"  Columnas: {df_60.columns.tolist()}")
        
        if 'Volume' in df_60.columns:
            vol_data = df_60['Volume'].dropna()
            print(f"  Datos de volumen: {len(vol_data)} valores")
            print(f"  Volumen reciente (últimos 5 días): {vol_data.tail(5).tolist()}")
            print(f"  Volumen mediano (últimos 30 días): {vol_data.tail(30).median()}")
        
        # Calcular volume_spike
        vs = _volume_spike(df_60)
        print(f"  Volume spike: {vs}")
        
        if vs is None:
            print(f"  ❌ Volume spike es None")
        else:
            print(f"  ✅ Volume spike calculado: {vs:.2f}x")
    except Exception as e:
        print(f"  ❌ Error: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
