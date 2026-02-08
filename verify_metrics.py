import requests
import json
import os
import time

def test_metrics():
    url = "http://localhost:8000/query"
    payload = {"question": "How many tracks are there?"}
    
    print(f"Sending request to {url}...")
    try:
        response = requests.post(url, json=payload)
        response.raise_for_status()
        data = response.json()
        
        print("Response received:")
        print(json.dumps(data, indent=2))
        
        if "metrics" in data:
            metrics = data["metrics"]
            print("\n✅ Metrics found in response:")
            print(f"Latency: {metrics.get('latency_seconds')}s")
            print(f"Tokens: {metrics.get('total_tokens')}")
            print(f"Cost: ${metrics.get('total_cost')}")
        else:
            print("\n❌ Metrics NOT found in response!")
            return

        # Check log file
        log_file = "observations.jsonl"
        if os.path.exists(log_file):
            print(f"\n✅ Log file {log_file} exists.")
            with open(log_file, "r") as f:
                lines = f.readlines()
                last_line = lines[-1]
                log_entry = json.loads(last_line)
                print("Last log entry:")
                print(json.dumps(log_entry, indent=2))
                
                if log_entry["question"] == payload["question"]:
                     print("\n✅ Log entry matches the query.")
                else:
                     print("\n❌ Log entry does not match the query.")
        else:
            print(f"\n❌ Log file {log_file} does NOT exist.")

    except Exception as e:
        print(f"\n❌ Error during test: {e}")

if __name__ == "__main__":
    # Wait a bit for the server to reload if it hasn't already
    time.sleep(2)
    test_metrics()
