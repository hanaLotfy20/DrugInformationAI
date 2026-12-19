import requests

URL = "https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json"

def total(params):
    r = requests.get(URL, params=params, timeout=30)
    return r.status_code, r.json()["metadata"]["total_elements"]

print("بدون فلتر :", total({"drug_name": "ibuprofen", "pagesize": 1}))
print("OTC فقط   :", total({"drug_name": "ibuprofen", "doctype": "34390-5", "pagesize": 1}))
print("Rx فقط    :", total({"drug_name": "ibuprofen", "doctype": "34391-3", "pagesize": 1}))