import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[2]
path = ROOT / "data" / "processed" / "labels_parsed.jsonl"

field = sys.argv[1] if len(sys.argv) > 1 else "ask_doctor_pharmacist"
word = (sys.argv[2] if len(sys.argv) > 2 else "condition worsens").lower()
n = int(sys.argv[3]) if len(sys.argv) > 3 else 2

shown = 0
with open(path, encoding="utf-8") as f:
    for line in f:
        rec = json.loads(line)
        text = rec.get(field, "")
        if word in text.lower():
            print("=" * 70)
            print("title:", rec["title"][:60], "|", rec["active_ingredients"])
            for ln in text.split("\n")[:25]:
                print(repr(ln[:160]))
            shown += 1
            if shown >= n:
                break
print("\nshown:", shown)