import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KB = ROOT / "data" / "processed" / "kb_chunks.jsonl"
LINK = "https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid="

UNIT = re.compile(r"\b(tsp|teaspoons?|ml|tablets?|caplets?|chewables?|softgels?)\b", re.I)
AGE = re.compile(r"\b(years?|yrs?|months?|age|weight|lbs?)\b", re.I)

hits = []
for line in open(KB, encoding="utf-8"):
    c = json.loads(line)
    if c["type"] in ("directions", "identity"):
        continue
    body = c["text"].split("\n", 1)[-1]
    rows = [l for l in body.split("\n") if "|" in l and UNIT.search(l) and AGE.search(l)]
    if len(rows) >= 2:
        hits.append((c, len(rows)))

print("Chunks outside 'directions' that contain a dosing table:", len(hits))
print("By section:", dict(Counter(c["type"] for c, _ in hits)))
print("Labels affected (weighted):", sum(c["n_labels"] for c, _ in hits))
print("\nTop 15 by number of labels:")
for c, n in sorted(hits, key=lambda x: -x[0]["n_labels"])[:15]:
    print("-" * 90)
    print(f"{c['n_labels']:4d} labels | {c['type']} | {' + '.join(c['ingredients'])}")
    print(f"     {LINK}{c['source_setid']}")
    first = next((l for l in c["text"].split("\n") if "|" in l), "")
    print(f"     row: {first[:100]}")