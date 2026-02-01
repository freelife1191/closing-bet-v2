import requests
import sys

def test_api():
    try:
        print("Testing /api/kr/signals endpoint...")
        response = requests.get('http://localhost:5001/api/kr/signals')
        
        if response.status_code == 200:
            data = response.json()
            print("\nAPI Response:")
            print(f"Status: {response.status_code}")
            print(f"Source: {data.get('source')}")
            print(f"Count: {data.get('count')}")
            
            signals = data.get('signals', [])
            if signals:
                print(f"\nSignals ({len(signals)}):")
                for s in signals:
                    print(f" - {s.get('name')} ({s.get('ticker')}) : Score {s.get('score')}")
                return True
            else:
                print("\nNo signals found in response.")
                return False
        else:
            print(f"API Error: {response.status_code}")
            print(response.text)
            return False
            
    except Exception as e:
        print(f"Connection failed: {e}")
        return False

if __name__ == "__main__":
    test_api()
