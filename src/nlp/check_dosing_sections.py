import json
import re
from collections import Counter
from pathlib import Path

root = Path(__file__).resolve().parents[2]
HEADER = re.compile(
    r"^(age|weight|body weight|children)\b[^|\n]*\|[^\n]*\b(dose|dosage|dosing)\b",
    re.I | re.M,
)
PHRASES = re.compile(
    r"dosage delivery device|^tsp\s*=\s*teaspoon|^tbsp\s*=\s*tablespoon",
    re.I | re.M,
)

by_type, total = Counter(), 0
with open(root / "data/processed/kb_chunks.jsonl", encoding="utf-8") as f:
    for line in f:
        c = json.loads(line)
        total += 1
        if c["type"] != "directions" and (HEADER.search(c["text"]) or PHRASES.search(c["text"])):
            by_type[c["type"]] += 1

print("chunks:", total)
print("non-directions chunks that contain a dosing table:", sum(by_type.values()))
for t, k in by_type.most_common():
    print(f"  {k:5d}  {t}")