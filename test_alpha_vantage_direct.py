"""Test directo de Alpha Vantage para depurar problemas."""
import os
import requests

API_KEY = "A8Z0UXO0NEOK5XYF"
BASE_URL = "https://www.alphavantage.co/query"

print("Test directo: Alpha Vantage OVERVIEW endpoint\n")
print("=" * 60)

# Test directo sin el wrapper
url = f"{BASE_URL}?function=OVERVIEW&symbol=AAPL&apikey={API_KEY}"
try:
    response = requests.get(url, timeout=10)
    print(f"Status: {response.status_code}")
    print(f"Response: {response.text[:500]}")
    
    if response.status_code == 200:
        data = response.json()
        print(f"Keys: {list(data.keys())}")
        if 'Note' in data:
            print(f"Rate limit message: {data['Note']}")
        if 'Information' in data:
            print(f"Info message: {data['Information']}")
except Exception as e:
    print(f"Error: {e}")