import json

from parse_labels import ROOT, parse_label

path = ROOT / "data" / "raw" / "sample_032decc5-9f7a-4f12-8ca4-a95a79a426c6.xml"
rec, other = parse_label(path)

for key, value in rec.items():
    if isinstance(value, str) and len(value) > 400:
        value = value[:400] + " ...[مقطوع]"
    print(f"--- {key} ---")
    print(json.dumps(value, ensure_ascii=False, indent=2) if not isinstance(value, str) else value)