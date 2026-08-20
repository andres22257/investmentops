"""Tests para verificar que earnings-screener siempre envía candidatos a la IA."""

from unittest.mock import patch, MagicMock
from investmentops.earnings_screener import screen_earnings_opportunities


def _create_mock_candidate(ticker, days_to_earnings=None, market_cap=1000000000, score=50.0):
    """Crea un mock de candidato con atributos técnicos necesarios."""
    candidate = MagicMock()
    candidate.ticker = ticker
    candidate.days_to_earnings = days_to_earnings
    candidate.market_cap = market_cap
    candidate.score = score
    # Atributos técnicos necesarios para _priority_key
    candidate.rsi_14 = 50.0
    candidate.rsi_signal = "neutral"
    candidate.ema_signal = "neutral"
    candidate.rvol_signal = "normal"
    candidate.order_flow_signal = "buy"
    candidate.bollinger_position = "between"
    candidate.short_interest_signal = "normal"
    candidate.put_call_signal = "neutral"
    candidate.sector_etf_momentum = 0.0
    candidate.news_sentiment_label = "neutral"
    candidate.momentum = 0.0
    return candidate


def test_screen_earnings_uses_fallback_when_no_candidates():
    """Test que screen_earnings_opportunities usa fallback cuando no hay candidatos."""
    # Mock que devuelve lista vacía (sin earnings próximos)
    mock_universe = ["AAPL", "MSFT", "GOOGL"]

    with patch("investmentops.earnings_screener.resolve_default_earnings_universe") as mock_resolve:
        mock_resolve.return_value = mock_universe

        # Mock de analyze_ticker_earnings_opportunity que devuelve candidatos
        # pero sin earnings próximos (days_to_earnings > 30)
        def side_effect(ticker):
            candidate = _create_mock_candidate(ticker, days_to_earnings=35)
            return candidate

        with patch("investmentops.earnings_screener.analyze_ticker_earnings_opportunity") as mock_analyze:
            mock_analyze.side_effect = side_effect

            # Mock del fallback
            mock_fallback_candidate = _create_mock_candidate("AAPL", days_to_earnings=None, score=60.0)

            with patch("investmentops.earnings_screener._fallback_earnings_candidates") as mock_fallback:
                mock_fallback.return_value = [mock_fallback_candidate]

                candidates = screen_earnings_opportunities(
                    ["AAPL", "MSFT", "GOOGL"],
                    days=30,
                    min_market_cap=500000000,
                )

                # Verificar que se llamó al fallback
                mock_fallback.assert_called_once()

                # Verificar que se devolvieron candidatos del fallback
                assert len(candidates) == 1
                assert candidates[0].ticker == "AAPL"
                assert candidates[0].days_to_earnings is None


def test_screen_earnings_returns_candidates_when_have_earnings():
    """Test que screen_earnings_opportunities devuelve candidatos con earnings cuando existen."""
    mock_universe = ["AAPL", "MSFT", "GOOGL"]

    with patch("investmentops.earnings_screener.resolve_default_earnings_universe") as mock_resolve:
        mock_resolve.return_value = mock_universe

        # Mock de analyze_ticker_earnings_opportunity que devuelve candidatos
        # con earnings próximos (days_to_earnings <= 30)
        def side_effect(ticker):
            candidate = _create_mock_candidate(ticker, days_to_earnings=10)
            return candidate

        with patch("investmentops.earnings_screener.analyze_ticker_earnings_opportunity") as mock_analyze:
            mock_analyze.side_effect = side_effect

            candidates = screen_earnings_opportunities(
                ["AAPL", "MSFT", "GOOGL"],
                days=30,
                min_market_cap=500000000,
            )

            # Verificar que NO se llamó al fallback
            assert len(candidates) == 3
            assert all(c.days_to_earnings == 10 for c in candidates)


def test_screen_earnings_filters_by_market_cap():
    """Test que screen_earnings_opportunities filtra por market cap."""
    with patch("investmentops.earnings_screener.resolve_default_earnings_universe") as mock_resolve:
        mock_resolve.return_value = ["AAPL", "MSFT"]

        def side_effect(ticker):
            market_cap = 100000000 if ticker == "AAPL" else 1000000000  # AAPL: $100M, MSFT: $1B
            candidate = _create_mock_candidate(ticker, days_to_earnings=10, market_cap=market_cap)
            return candidate

        with patch("investmentops.earnings_screener.analyze_ticker_earnings_opportunity") as mock_analyze:
            mock_analyze.side_effect = side_effect

            candidates = screen_earnings_opportunities(
                ["AAPL", "MSFT"],
                days=30,
                min_market_cap=500000000,  # $500M mínimo
            )

            # Solo MSFT debe pasar el filtro
            assert len(candidates) == 1
            assert candidates[0].ticker == "MSFT"
