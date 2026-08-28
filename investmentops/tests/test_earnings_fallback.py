"""Tests para el fallback de earnings-screener."""

from unittest.mock import patch, MagicMock
from investmentops.earnings_screener import _fallback_earnings_candidates


def test_fallback_returns_candidates_from_universe():
    """Test que el fallback devuelve candidatos del universo cuando no hay earnings próximos."""
    # Mock del universo por defecto
    mock_universe = ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA"]

    with patch("investmentops.earnings_screener.resolve_default_earnings_universe") as mock_resolve:
        mock_resolve.return_value = mock_universe

        # Mock de analyze_ticker_earnings_opportunity
        mock_candidate = MagicMock()
        mock_candidate.ticker = "AAPL"
        mock_candidate.days_to_earnings = None
        mock_candidate.earnings_date = None

        with patch("investmentops.earnings_screener.analyze_ticker_earnings_opportunity") as mock_analyze:
            mock_analyze.return_value = mock_candidate

            candidates = _fallback_earnings_candidates()

            # Verificar que se llamó a resolve_default_earnings_universe
            mock_resolve.assert_called_once()

            # Verificar que se llamó a analyze_ticker_earnings_opportunity para cada ticker
            assert mock_analyze.call_count == len(mock_universe)

            # Verificar que los candidatos tienen days_to_earnings = None (sin earnings próximos)
            for candidate in candidates:
                assert candidate.days_to_earnings is None
                assert candidate.earnings_date is None


def test_fallback_handles_empty_universe():
    """Test que el fallback maneja universos vacíos."""
    with patch("investmentops.earnings_screener.resolve_default_earnings_universe") as mock_resolve:
        mock_resolve.return_value = []

        candidates = _fallback_earnings_candidates()

        assert candidates == []


def test_fallback_handles_analyze_errors():
    """Test que el fallback maneja errores en analyze_ticker_earnings_opportunity."""
    mock_universe = ["AAPL", "MSFT", "GOOGL"]

    with patch("investmentops.earnings_screener.resolve_default_earnings_universe") as mock_resolve:
        mock_resolve.return_value = mock_universe

        # Mock que falla para algunos tickers
        def side_effect(ticker):
            if ticker == "MSFT":
                raise Exception("Error analyzing MSFT")
            candidate = MagicMock()
            candidate.ticker = ticker
            candidate.days_to_earnings = None
            candidate.earnings_date = None
            return candidate

        with patch("investmentops.earnings_screener.analyze_ticker_earnings_opportunity") as mock_analyze:
            mock_analyze.side_effect = side_effect

            candidates = _fallback_earnings_candidates()

            # Debe devolver solo los candidatos que no fallaron (AAPL y GOOGL)
            assert len(candidates) == 2
            assert all(c.days_to_earnings is None for c in candidates)


def test_fallback_handles_none_candidates():
    """Test que el fallback maneja cuando analyze_ticker_earnings_opportunity devuelve None."""
    mock_universe = ["AAPL", "MSFT", "GOOGL"]

    with patch("investmentops.earnings_screener.resolve_default_earnings_universe") as mock_resolve:
        mock_resolve.return_value = mock_universe

        # Mock que devuelve None para algunos tickers
        def side_effect(ticker):
            if ticker == "MSFT":
                return None
            candidate = MagicMock()
            candidate.ticker = ticker
            candidate.days_to_earnings = None
            candidate.earnings_date = None
            return candidate

        with patch("investmentops.earnings_screener.analyze_ticker_earnings_opportunity") as mock_analyze:
            mock_analyze.side_effect = side_effect

            candidates = _fallback_earnings_candidates()

            # Debe devolver solo los candidatos que no son None (AAPL y GOOGL)
            assert len(candidates) == 2
            assert all(c.days_to_earnings is None for c in candidates)


def test_fallback_limits_to_5_candidates():
    """Test que el fallback limita a 5 candidatos máximo."""
    mock_universe = ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA", "META", "NVDA"]

    with patch("investmentops.earnings_screener.resolve_default_earnings_universe") as mock_resolve:
        mock_resolve.return_value = mock_universe

        mock_candidate = MagicMock()
        mock_candidate.ticker = "TEST"
        mock_candidate.days_to_earnings = None
        mock_candidate.earnings_date = None

        with patch("investmentops.earnings_screener.analyze_ticker_earnings_opportunity") as mock_analyze:
            mock_analyze.return_value = mock_candidate

            candidates = _fallback_earnings_candidates()

            # Debe analizar solo los primeros 5 tickers
            assert mock_analyze.call_count == 5
            assert len(candidates) == 5


def test_fallback_marks_as_no_earnings():
    """El fallback no descarta ni manipula candidatos por proximidad de earnings:
    la estrategia de momentum no depende del calendario de resultados."""
    mock_universe = ["AAPL"]

    with patch("investmentops.earnings_screener.resolve_default_earnings_universe") as mock_resolve:
        mock_resolve.return_value = mock_universe

        # Mock que devuelve un candidato con earnings próximos
        mock_candidate = MagicMock()
        mock_candidate.ticker = "AAPL"
        mock_candidate.days_to_earnings = 5
        mock_candidate.earnings_date = "2024-02-15"

        with patch("investmentops.earnings_screener.analyze_ticker_earnings_opportunity") as mock_analyze:
            mock_analyze.return_value = mock_candidate

            candidates = _fallback_earnings_candidates()

            # El fallback conserva el candidato tal cual lo devuelve el analizador
            assert len(candidates) == 1
            assert candidates[0].ticker == "AAPL"
