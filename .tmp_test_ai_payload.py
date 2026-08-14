import json
from types import SimpleNamespace

# Minimal fake position object
class FakePosition:
    def __init__(self, ticker, shares, average_cost):
        self.ticker = ticker
        self.shares = shares
        self.average_cost = average_cost

# Import module under test
import importlib
import investmentops.core.orchestrator as o

# Fake provider capturing payload
class FakeProvider:
    def __init__(self):
        self.last_prompt = None
        self.last_data = None
    def complete(self, prompt, data=None):
        # capture and print payload
        print('---PROMPT---')
        print(prompt[:500])
        print('---DATA---')
        try:
            print(json.dumps(data, default=str)[:2000])
        except Exception:
            print(str(data)[:2000])
        return SimpleNamespace(content='FAKE_RESPONSE')

# Patches
def fake_resolve_agent_provider(name, cfg):
    return SimpleNamespace(provider='fake', ai_model='fake')

def fake_build_ai_provider(provider_name, config=None):
    return FakeProvider()

# Apply patches
o.resolve_agent_provider = fake_resolve_agent_provider
o.build_ai_provider = fake_build_ai_provider

# Prepare minimal inputs
positions = [FakePosition('KGC', 3.885, 25.74), FakePosition('BZ', 12.1951, 16.50)]
current_prices = {'KGC': 26.85, 'BZ': 15.42}
portfolio_value = 1178.36
risk_profile = 'aggressive'

# Run the function
res = o._summarize_review_with_ai(positions, current_prices, portfolio_value, risk_profile, config={})
print('---RESULT---')
print(res)
print('Script finished')
