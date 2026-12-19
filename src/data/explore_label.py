import requests
import xml.etree.ElementTree as ET

BASE = "https://dailymed.nlm.nih.gov/dailymed/services/v2"
SETID = "032decc5-9f7a-4f12-8ca4-a95a79a426c6"  # Publix ibuprofen

resp = requests.get(f"{BASE}/spls/{SETID}.xml", timeout=60)
print("Status:", resp.status_code)

path = f"data/raw/sample_{SETID}.xml"
with open(path, "wb") as f:
    f.write(resp.content)
print("Saved:", path, "| size:", len(resp.content), "bytes")

NS = {"h": "urn:hl7-org:v3"}
root = ET.fromstring(resp.content)

doc_code = root.find("h:code", NS)
print("Document type:", doc_code.get("code"), "-", doc_code.get("displayName"))

print("\nSections:")
for sec in root.iter("{urn:hl7-org:v3}section"):
    code = sec.find("h:code", NS)
    if code is None:
        continue
    t = sec.find("h:title", NS)
    title = "".join(t.itertext()).strip() if t is not None else ""
    print(code.get("code"), "|", code.get("displayName"), "|", title[:60])