"""Test para verificar que el portafolio se carga correctamente."""
from investmentops.data_layer import load_portfolio_profile
from investmentops.config import load_config

try:
    config = load_config()
    portfolio = load_portfolio_profile("portfolio.toml", config=config)
    
    print(f"Cash: {portfolio.cash}")
    print(f"Risk Profile: {portfolio.risk_profile}")
    print(f"Positions: {len(portfolio.positions)}")
    
    for pos in portfolio.positions:
        print(f"  - {pos.ticker}: {pos.shares} shares @ ${pos.average_cost}")
        
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()