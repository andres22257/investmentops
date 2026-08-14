from investmentops.sec_edgar import fetch_filings_metadata
import json

print(json.dumps(fetch_filings_metadata('AAPL', limit=1), indent=2, ensure_ascii=False))
