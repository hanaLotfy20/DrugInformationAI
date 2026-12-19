import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
chunks = []
with open(ROOT / "data" / "processed" / "kb_chunks.jsonl", encoding="utf-8") as f:
    for line in f:
        chunks.append(json.loads(line))

DIRECTION_LIKE = re.compile(
    r"^(apply|take|shake|mix|rinse|spray|massage|wash|adults?|children|do not|swallow|chew|"
    r"directions?)\b", re.I)

uses = [c for c in chunks if c["type"] == "uses"]
bad = []
for c in uses:
    body = c["text"].split("\n", 1)[1].lstrip("•■♦ ").strip()
    if DIRECTION_LIKE.search(body):
        bad.append((c, body))

print("Uses chunks:", len(uses), "| look like directions:", len(bad))
print("\nBy ingredient:")
for ing, n in Counter(" + ".join(c["ingredients"]) for c, _ in bad).most_common(12):
    print(f"  {n:3d}  {ing}")
print("\nExamples:")
for c, body in sorted(bad, key=lambda x: -x[0]["n_labels"])[:10]:
    print(f"  {c['n_labels']:4d} labels | {' + '.join(c['ingredients'])[:30]:30} | {body[:110]!r}")