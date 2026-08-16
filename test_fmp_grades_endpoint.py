"""Test del nuevo endpoint de FMP grades."""
import requests

API_KEY = "j60OPyze1KcvaD4pBCjirpdE0OlzlNs1"

print("Test: Nuevos endpoints de FMP Grades\n")
print("=" * 60)

ticker = "AAPL"

# Test 1: grades endpoint
print("\nTest 1: /stable/grades endpoint")
print("-" * 60)
url = f"https://financialmodelingprep.com/stable/grades?symbol={ticker}&apikey={API_KEY}"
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

# Test 2: grades-consensus endpoint
print("\nTest 2: /stable/grades-consensus endpoint")
print("-" * 60)
url = f"https://financialmodelingprep.com/stable/grades-consensus?symbol={ticker}&apikey={API_KEY}"
try:
    response = requests.get(url, timeout=10)
    print(f"Status: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"Datos: {data}")
    else:
        print(f"Error: {response.text}")
except Exception as e:
    print(f"Error: {e}")

# Test 3: grades-summary endpoint
print("\nTest 3: /stable/grades-summary endpoint")
print("-" * 60)
url = f"https://financialmodelingprep.com/stable/grades-summary?symbol={ticker}&apikey={API_KEY}"
try:
    response = requests.get(url, timeout=10)
    print(f"Status: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"Datos: {data}")
    else:
        print(f"Error: {response.text}")
except Exception as e:
    print(f"Error: {e}")