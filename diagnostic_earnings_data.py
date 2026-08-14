#!/usr/bin/env python3
"""Diagnóstico de disponibilidad de datos de earnings para Revenue Beat Rate."""

import sys
from pathlib import Path
import yfinance as yf
import pandas as pd
from datetime import date

# Test tickers: small, mid, large cap
TEST_TICKERS = ["DELL", "REPL", "WOLF", "AAPL", "MSFT", "COIN"]

def diagnose_ticker(ticker: str) -> dict:
    """Diagnostica qué datos están disponibles para un ticker."""
    print(f"\n{'='*60}")
    print(f"Diagnosticando: {ticker}")
    print('='*60)
    
    try:
        asset = yf.Ticker(ticker)
        info = getattr(asset, "info", None) or {}
        
        # 1. Información básica
        print(f"✓ Ticker encontrado: {ticker}")
        print(f"  - Nombre: {info.get('shortName') or info.get('longName') or 'N/A'}")
        print(f"  - Sector: {info.get('sector') or 'N/A'}")
        print(f"  - Market Cap: {info.get('marketCap') or 'N/A'}")
        
        # 2. Earnings history (yfinance)
        print("\n📊 Earnings History (yfinance.Ticker.earnings_history):")
        earnings_history = getattr(asset, "earnings_history", None)
        if earnings_history is not None:
            if isinstance(earnings_history, pd.DataFrame):
                print(f"  ✓ Disponible como DataFrame: {len(earnings_history)} filas")
                print(f"    Columns: {list(earnings_history.columns)}")
                print(f"    Primeras 2 filas:")
                for col in ['epsActual', 'epsEstimate', 'revenueActual', 'revenueEstimate', 'date', 'period']:
                    if col in earnings_history.columns:
                        print(f"      {col}: {list(earnings_history[col].head(2).values)}")
            else:
                print(f"  Tipo: {type(earnings_history)}")
        else:
            print(f"  ✗ No disponible")
        
        # 3. Quarterly earnings
        print("\n📈 Quarterly Financials:")
        q_financials = getattr(asset, "quarterly_financials", None)
        if q_financials is not None:
            if isinstance(q_financials, pd.DataFrame):
                print(f"  ✓ Disponible: {len(q_financials)} filas")
                print(f"    Columns: {list(q_financials.columns)}")
            else:
                print(f"  Tipo: {type(q_financials)}")
        else:
            print(f"  ✗ No disponible")
        
        # 4. Calendar (next earnings)
        print("\n📅 Calendar (Upcoming Earnings):")
        calendar = getattr(asset, "calendar", None)
        if calendar is not None:
            print(f"  ✓ Disponible")
            if isinstance(calendar, dict):
                for key in ["Earnings Date", "earningsDate", "earnings_date", "date"]:
                    if key in calendar:
                        print(f"    {key}: {calendar[key]}")
                # Show upcoming earnings date estimate
                if "Earnings Date" in calendar:
                    print(f"    Earnings Date: {calendar['Earnings Date']}")
                if "Earnings Average" in calendar:
                    print(f"    EPS Estimate: {calendar['Earnings Average']}")
                if "Revenue Average" in calendar:
                    print(f"    Revenue Estimate: {calendar['Revenue Average']}")
        else:
            print(f"  ✗ No disponible")
        
        # 5. Income statement (financials)
        print("\n💰 Income Statement (quarterly_income_stmt):")
        q_income = getattr(asset, "quarterly_income_stmt", None)
        if q_income is not None:
            if isinstance(q_income, pd.DataFrame):
                print(f"  ✓ Disponible: {len(q_income)} columnas (períodos)")
                relevant_keys = ["Total Revenue", "totalRevenue", "Net Income", "netIncome"]
                for key in relevant_keys:
                    if key in q_income.index:
                        vals = q_income.loc[key].head(2).values
                        print(f"    {key}: {list(vals)}")
            else:
                print(f"  Tipo: {type(q_income)}")
        else:
            print(f"  ✗ No disponible")
        
        # 6. History (price data for post-earnings reactions)
        print("\n💹 Price History:")
        try:
            history = asset.history(period="1y", interval="1d")
            if isinstance(history, pd.DataFrame) and not history.empty:
                print(f"  ✓ Disponible: {len(history)} días de datos")
                print(f"    Primeras/últimas 3 filas:")
                print(history[['Close']].head(3))
            else:
                print(f"  ✗ Sin datos")
        except Exception as e:
            print(f"  ✗ Error: {e}")
        
        return {
            "ticker": ticker,
            "earnings_history": earnings_history is not None,
            "quarterly_financials": q_financials is not None,
            "calendar": calendar is not None,
            "quarterly_income_stmt": q_income is not None,
            "price_history": True,  # Usually available
        }
    except Exception as e:
        print(f"✗ Error al procesar {ticker}: {e}")
        return {
            "ticker": ticker,
            "error": str(e),
        }

def main():
    """Run diagnostics for all test tickers."""
    print("\n" + "="*60)
    print("DIAGNÓSTICO DE DISPONIBILIDAD DE DATOS DE EARNINGS")
    print("="*60)
    print(f"Probando: {', '.join(TEST_TICKERS)}")
    
    results = []
    for ticker in TEST_TICKERS:
        result = diagnose_ticker(ticker)
        results.append(result)
    
    # Summary
    print("\n" + "="*60)
    print("RESUMEN")
    print("="*60)
    df_summary = pd.DataFrame(results)
    print(df_summary)
    
    print("\n📊 CONCLUSIONES:")
    print("-" * 60)
    
    # Check which data sources have earnings_history
    has_earnings_history = [r for r in results if r.get("earnings_history") and not r.get("error")]
    print(f"✓ Tickers con earnings_history (yfinance): {len(has_earnings_history)}/{len(TEST_TICKERS)}")
    if has_earnings_history:
        print(f"  - {', '.join(r['ticker'] for r in has_earnings_history)}")
    
    # Check which have quarterly financials
    has_q_financials = [r for r in results if r.get("quarterly_financials") and not r.get("error")]
    print(f"✓ Tickers con quarterly_financials: {len(has_q_financials)}/{len(TEST_TICKERS)}")
    if has_q_financials:
        print(f"  - {', '.join(r['ticker'] for r in has_q_financials)}")
    
    print("\n🔍 RECOMENDACIONES:")
    print("-" * 60)
    if len(has_earnings_history) < len(TEST_TICKERS):
        print("⚠️  No todos los tickers tienen earnings_history de yfinance")
        print("   → Necesario implementar fuente alternativa (SEC EDGAR, FMP, etc.)")
    
    if len(has_q_financials) < len(TEST_TICKERS):
        print("⚠️  No todos los tickers tienen quarterly_financials")
        print("   → Considerar SEC EDGAR como fuente principal")

if __name__ == "__main__":
    main()
