"""Usage: python src\\nlp\\show_chunks.py <chunk_type> <word> [how_many]
Prints a few chunks of that type whose text contains the word."""
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[2]
typ = sys.argv[1]
word = sys.argv[2].lower()
limit = int(sys.argv[3]) if len(sys.argv) > 3 else 3
n = 0
with open(root / "data/processed/kb_chunks.jsonl", encoding="utf-8") as f:
    for line in f:
        c = json.loads(line)
        if c["type"] == typ and word in c["text"].lower():
            print("=" * 60)
            print(c["chunk_id"], c.get("ingredients"), c.get("source_setid"))
            print(c["text"][:1500])
            n += 1
            if n >= limit:
                break
print("found:", n)