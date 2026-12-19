import json
from pathlib import Path

root = Path(__file__).resolve().parents[2]
chars = ["\u00bd", "\u255c", "\ufffd", "\u00bc", "\u00be"]
cnt = {c: 0 for c in chars}
total = 0
with open(root / "data/processed/kb_chunks.jsonl", encoding="utf-8") as f:
    for line in f:
        t = json.loads(line)["text"]
        total += 1
        for c in chars:
            if c in t:
                cnt[c] += 1
print("chunks:", total)
for c in chars:
    print(ascii(c), cnt[c])