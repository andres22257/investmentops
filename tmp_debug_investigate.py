from unittest.mock import patch, Mock
from investmentops.core.orchestrator import investigate
from investmentops.tests.test_core_orchestrator_strategies_integration import _mock_response, _fmp_get_side_effect, _mock_anthropic_response, _full_config

with patch('investmentops.data_providers.fundamentals.requests.get') as mock_fmp_get, \
     patch('investmentops.ai_providers.anthropic_provider.requests.post') as mock_post, \
     patch('investmentops.data_providers.news.requests.get') as mock_news_get:
    mock_fmp_get.side_effect = _fmp_get_side_effect
    mock_post.return_value = _mock_anthropic_response()
    mock_news_get.return_value = _mock_response([])

    res = investigate('AAPL', config=_full_config())
    print('analysis_ids:', [a.analysis_id for a in res.analysis_results])
    print('failures:', [(f.identifier, f.reason) for f in res.failures])
