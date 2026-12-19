import json
from pathlib import Path

root = Path(__file__).resolve().parents[2]
n = 0
with open(root / "data/processed/kb_chunks.jsonl", encoding="utf-8") as f:
    for line in f:
        c = json.loads(line)
        t = c["text"].lower()
        if c["type"] == "ask_doctor_pharmacist" and "tsp" in t and "age" in t:
            print("=" * 60)
            print(c["chunk_id"], c.get("ingredients"), c.get("source_setid"))
            print(c["text"][:1200])
            n += 1
            if n >= 3:
                break
print("found:", n)