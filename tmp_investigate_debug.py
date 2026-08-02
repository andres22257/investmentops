from investmentops.core.orchestrator import investigate
from investmentops.tests.test_core_orchestrator_strategies_integration import _full_config, _mock_response, _mock_anthropic_response, _fmp_get_side_effect
from unittest.mock import patch

with patch('investmentops.data_providers.fundamentals.requests.get') as mock_get,
     patch('investmentops.ai_providers.anthropic_provider.requests.post') as mock_post,
     patch('investmentops.data_providers.news.requests.get') as mock_news_get:
    mock_get.side_effect = _fmp_get_side_effect
    mock_post.return_value = _mock_anthropic_response()
    mock_news_get.return_value = _mock_response([])
    result = investigate('AAPL', config=_full_config())
    print([a.analysis_id for a in result.analysis_results])
    print([(f.identifier, f.stage, str(f.reason)) for f in result.failures])