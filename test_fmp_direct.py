"""Test directo del endpoint de FMP analyst ratings."""
import requests

API_KEY = "j60OPyze1KcvaD4pBCjirpdE0OlzlNs1"
BASE_URL = "https://financialmodelingprep.com/api/v3"

print("Test directo: FMP Analyst Ratings endpoint\n")
print("=" * 60)

ticker = "AAPL"
url = f"{BASE_URL}/analyst-ratings/{ticker}?apikey={API_KEY}"

try:
    response = requests.get(url, timeout=10)
    print(f"Status: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        print(f"Datos recibidos: {type(data)}")
        if isinstance(data, list):
            print(f"Longitud: {len(data)}")
            if len(data) > 0:
                print(f"Primer elemento: {data[0]}")
        else:
            print(f"Datos: {data}")
    else:
        print(f"Error: {response.text}")
        
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()