#!/usr/bin/env python3
"""
Debug script to investigate Revenue Beat Rate data availability
across yfinance, yfinance alternatives, and SEC EDGAR.

Tests: DELL, REPL, WOLF, and a few others to understand data patterns.
"""

import sys
import json
from pathlib import Path
from datetime import datetime, timezone

# Ensure investmentops is importable
sys.path.insert(0, str(Path(__file__).parent))

import yfinance as yf
import pandas as pd


def test_yfinance_earnings_history():
    """Test yfinance earnings_history for revenue data availability."""
    print("\n" + "="*80)
    print("TEST 1: yfinance earnings_history() - Revenue Data Availability")
    print("="*80)
    
    test_tickers = ["DELL", "REPL", "WOLF", "AAPL", "MSFT", "NVDA", "AMD", "COST"]
    
    for ticker in test_tickers:
        print(f"\n{ticker}:")
        try:
            asset = yf.Ticker(ticker)
            history = getattr(asset, "earnings_history", None)
            
            if isinstance(history, pd.DataFrame):
                print(f"  earnings_history exists: DataFrame with {len(history)} rows")
                print(f"  Columns: {list(history.columns)}")
                
                # Check for revenue columns
                has_rev_actual = "revenueActual" in history.columns
                has_rev_estimate = "revenueEstimate" in history.columns
                
                print(f"  revenueActual present: {has_rev_actual}")
                print(f"  revenueEstimate present: {has_rev_estimate}")
                
                if has_rev_actual or has_rev_estimate:
                    # Show sample data
                    print(f"  Sample data (first 3 rows):")
                    for idx, row in history.head(3).iterrows():
                        print(f"    {idx}: epsActual={row.get('epsActual')}, "
                              f"epsEstimate={row.get('epsEstimate')}, "
                              f"revenueActual={row.get('revenueActual')}, "
                              f"revenueEstimate={row.get('revenueEstimate')}")
                else:
                    print(f"  ⚠️  No revenue data in earnings_history")
            elif isinstance(history, (list, tuple)):
                print(f"  earnings_history exists: {type(history).__name__} with {len(history)} items")
                if history:
                    print(f"  First item keys: {list(history[0].keys())}")
            else:
                print(f"  earnings_history: {type(history)} (no earnings data)")
                
        except Exception as e:
            print(f"  ERROR: {e}")


def test_yfinance_quarterly_earnings():
    """Test yfinance quarterly_earnings for revenue data."""
    print("\n" + "="*80)
    print("TEST 2: yfinance quarterly_earnings - Revenue Data Availability")
    print("="*80)
    
    test_tickers = ["DELL", "REPL", "WOLF", "AAPL", "MSFT"]
    
    for ticker in test_tickers:
        print(f"\n{ticker}:")
        try:
            asset = yf.Ticker(ticker)
            q = getattr(asset, "quarterly_earnings", None)
            
            if isinstance(q, pd.DataFrame):
                print(f"  quarterly_earnings exists: DataFrame with {len(q)} rows")
                print(f"  Columns: {list(q.columns)}")
                
                # Check for relevant columns
                has_reported_eps = "reportedEPS" in q.columns
                has_estimated_eps = "estimatedEPS" in q.columns
                
                print(f"  reportedEPS: {has_reported_eps}")
                print(f"  estimatedEPS: {has_estimated_eps}")
                
                if has_reported_eps or has_estimated_eps:
                    print(f"  Sample data (first 2 rows):")
                    for idx, row in q.head(2).iterrows():
                        print(f"    {idx}: reportedEPS={row.get('reportedEPS')}, "
                              f"estimatedEPS={row.get('estimatedEPS')}")
            else:
                print(f"  quarterly_earnings: {type(q)}")
                
        except Exception as e:
            print(f"  ERROR: {e}")


def test_yfinance_info_estimates():
    """Test if yfinance info dict has revenue estimates."""
    print("\n" + "="*80)
    print("TEST 3: yfinance info - Current Revenue Estimates")
    print("="*80)
    
    test_tickers = ["DELL", "REPL", "WOLF", "AAPL", "MSFT"]
    
    for ticker in test_tickers:
        print(f"\n{ticker}:")
        try:
            asset = yf.Ticker(ticker)
            info = getattr(asset, "info", None) or {}
            
            # Look for estimate-related fields
            estimate_fields = [k for k in info.keys() if 'estimate' in k.lower() or 'revenue' in k.lower()]
            
            if estimate_fields:
                print(f"  Estimate-related fields: {len(estimate_fields)}")
                for field in estimate_fields[:5]:  # Show first 5
                    print(f"    {field}: {info[field]}")
            else:
                print(f"  No estimate-related fields found")
                
        except Exception as e:
            print(f"  ERROR: {e}")


def test_sec_edgar_revenue():
    """Test if SEC EDGAR integration can extract revenue."""
    print("\n" + "="*80)
    print("TEST 4: SEC EDGAR - Revenue Data Extraction")
    print("="*80)
    
    try:
        from investmentops.sec_edgar import recent_sec_filing_date, analyze_filings_for_insights
        
        test_tickers = ["DELL", "REPL", "WOLF", "AAPL", "MSFT"]
        
        for ticker in test_tickers:
            print(f"\n{ticker}:")
            
            # Try to get filing date
            try:
                filing_date = recent_sec_filing_date(ticker)
                print(f"  Most recent filing: {filing_date}")
            except Exception as e:
                print(f"  SEC filing date lookup failed: {e}")
            
            # Try to get filing insights
            try:
                insights = analyze_filings_for_insights(ticker, limit=1)
                if insights:
                    print(f"  Filing insights available: {len(insights)} insights")
                    for i, insight in enumerate(insights[:1]):
                        print(f"    Insight {i}: {list(insight.keys())}")
                else:
                    print(f"  No filing insights found")
            except Exception as e:
                print(f"  Filing insights lookup failed: {e}")
                
    except ImportError as e:
        print(f"  SEC EDGAR module not available: {e}")


def test_earnings_screener_directly():
    """Test analyze_ticker_earnings_opportunity to see actual revenue beat rate."""
    print("\n" + "="*80)
    print("TEST 5: Actual Earnings Screener Results")
    print("="*80)
    
    try:
        from investmentops.earnings_screener import analyze_ticker_earnings_opportunity
        
        test_tickers = ["DELL", "REPL", "WOLF", "AAPL", "COST"]
        
        for ticker in test_tickers:
            print(f"\n{ticker}:")
            try:
                result = analyze_ticker_earnings_opportunity(ticker)
                
                if result is None:
                    print(f"  analyze_ticker_earnings_opportunity returned None")
                else:
                    print(f"  Score: {result.score:.2f}")
                    print(f"  Classification: {result.classification}")
                    print(f"  EPS beat rate: {result.eps_beat_rate}")
                    print(f"  Revenue beat rate: {result.revenue_beat_rate}")
                    print(f"  Avg EPS surprise: {result.avg_eps_surprise}")
                    print(f"  Avg revenue surprise: {result.avg_revenue_surprise}")
                    print(f"  Avg next day return: {result.avg_next_day_return}")
                    print(f"  Positive next day rate: {result.positive_next_day_rate}")
                    print(f"  Earnings date: {result.earnings_date}")
                    print(f"  Days to earnings: {result.days_to_earnings}")
                    print(f"  Num earnings observations: {result.num_earnings_observations}")
                    print(f"  Analysis confidence: {result.analysis_confidence}")
                    
            except Exception as e:
                print(f"  ERROR: {e}")
                import traceback
                traceback.print_exc()
                
    except ImportError as e:
        print(f"  Earnings screener module not available: {e}")


if __name__ == "__main__":
    print(f"\nDebug Revenue Data Availability - {datetime.now(timezone.utc).isoformat()}")
    
    test_yfinance_earnings_history()
    test_yfinance_quarterly_earnings()
    test_yfinance_info_estimates()
    test_sec_edgar_revenue()
    test_earnings_screener_directly()
    
    print("\n" + "="*80)
    print("DEBUG COMPLETE")
    print("="*80)
