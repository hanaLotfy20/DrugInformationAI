import json
import requests

URL = "https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json"

response = requests.get(
    URL,
    params={"drug_name": "ibuprofen", "pagesize": 5},
    timeout=30,
)

print("Status:", response.status_code)
print("URL:", response.url)

data = response.json()
print(json.dumps(data, indent=2)[:3000])