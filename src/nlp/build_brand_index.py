import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "nlp"
OUT.mkdir(parents=True, exist_ok=True)

MIN_LABELS = 3
MIN_SHARE = 0.8

GENERIC = {
    "drug", "facts", "tablets", "tablet", "capsules", "capsule", "caplets", "caplet",
    "softgels", "liquid", "gels", "gel", "cream", "ointment", "spray", "drops",
    "lozenges", "chewable", "chewables", "children", "childrens", "child", "kids",
    "infant", "infants", "adult", "adults", "pain", "relief", "reliever", "cold",
    "cough", "sinus", "flu", "night", "nighttime", "daytime", "extra", "maximum",
    "regular", "strength", "original", "anti", "antacid", "antihistamine", "allergy",
    "fever", "reducer", "headache", "sleep", "toothpaste", "mouthwash", "rinse",
    "fluoride", "whitening", "mint", "cherry", "orange", "grape", "berry", "fresh",
    "cool", "with", "first", "aid", "skin", "care", "acne", "wash", "cleanser",
    "itch", "itching", "dandruff", "shampoo", "daily", "hour", "hours", "dual",
    "action", "multi", "symptom", "severe", "complete", "advanced", "ultra", "plus",
    "free", "natural", "sensitive", "clean", "clear", "pure", "total", "healthy",
    "medicated", "topical", "oral", "dental", "wipes", "pads", "patch", "roll",
    "stick", "foam", "lotion", "solution", "suspension", "syrup", "powder", "mist",
    "pump", "kit", "pack", "value", "size", "fast", "rapid", "quick", "instant",
    "long", "lasting", "soothing", "cooling", "warming", "arthritis", "muscle",
    "back", "joint", "stomach", "acid", "heartburn", "gas", "diarrhea", "laxative",
    "stool", "softener", "mucus", "chest", "congestion", "decongestant", "expectorant",
    "suppressant", "throat", "sore", "wart", "remover", "corn", "callus", "foot",
    "antifungal", "hemorrhoidal", "this", "that", "from", "your",
}

ings = set()
with open(ROOT / "data" / "processed" / "kb_chunks.jsonl", encoding="utf-8") as f:
    for line in f:
        ings.update(json.loads(line)["ingredients"])
(OUT / "kb_ingredients.json").write_text(json.dumps(sorted(ings)), encoding="utf-8")

counts = defaultdict(Counter)
with open(ROOT / "data" / "processed" / "labels_scoped.jsonl", encoding="utf-8") as f:
    for line in f:
        g = json.loads(line)
        key = tuple(g["canonical_ingredients"])
        seen = set()
        for b in g["brand_names"]:
            words = re.findall(r"[a-z]+", b.lower())
            if not words:
                continue
            tok = words[0]
            if len(tok) < 4 or tok in GENERIC or tok in seen:
                continue
            seen.add(tok)
            counts[tok][key] += g["n_labels"]

index = {}
for tok, c in counts.items():
    total = sum(c.values())
    key, top = c.most_common(1)[0]
    share = top / total
    if total < MIN_LABELS or share < MIN_SHARE:
        continue
    if tok in " ".join(key).lower():   # الاسم نفسه اسم المادة
        continue
    index[tok] = {"ingredients": list(key), "labels": total, "share": round(share, 2)}

ordered = dict(sorted(index.items(), key=lambda kv: -kv[1]["labels"]))
(OUT / "brand_index.json").write_text(
    json.dumps(ordered, ensure_ascii=False, indent=1), encoding="utf-8")

print("KB ingredient names:", len(ings))
print("Brand tokens found:", len(ordered))
print("\nTop 120 brand tokens (review them!):")
for tok, v in list(ordered.items())[:120]:
    print(f"  {tok:16} {v['labels']:5d} labels | share {v['share']:.0%} | "
          f"{' + '.join(v['ingredients'])[:60]}")