import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KB = ROOT / "data" / "processed" / "kb_chunks.jsonl"

AGE = re.compile(r"\b(years?|yrs?|months?|mos?|weeks?)\b", re.I)
DOSE = re.compile(
    r"\b(ml|tsp|teaspoons?|tablets?|caplets?|chewables?|dropperfuls?|droppers?|drops?|"
    r"softgels?|capsules?|packets?|doses?)\b|ask a doctor|consult|do not use|not recommended",
    re.I)
NUMERIC = re.compile(r"\d")
HEADER_WORDS = re.compile(r"\b(weight|age|dose|dosage)\b", re.I)
EVERY = re.compile(r"every\s+\d+(?:\s*(?:to|-|–)\s*\d+)?\s*hours?", re.I)
MAXDAY = re.compile(
    r"(?:not|no)\s+(?:give\s+|use\s+|take\s+)?more than\s+\d+[^.\n]{0,60}?24\s*hours?", re.I)
TIMES_DAY = re.compile(r"\d+\s*(?:to|-|–)?\s*\d*\s*times?\s*(?:a|per)\s*day|once daily|twice daily", re.I)
LIQUID = re.compile(r"suspension|solution|syrup|elixir|drops|liquid(?! filled)")
CHEW = re.compile(r"chewable|disintegrating")
TOPICAL = re.compile(r"cream|gel|ointment|spray|lotion|patch|paste|foam|swab|rinse|shampoo|stick|powder")
SOLID = re.compile(r"tablet|capsule|caplet|softgel|lozenge")


def form_class(forms):
    f = " ".join(forms).lower()
    if LIQUID.search(f):
        return "liquid"
    if CHEW.search(f):
        return "chewable"
    if TOPICAL.search(f):
        return "topical"
    if SOLID.search(f):
        return "solid"
    return "other"


def parse_row(line):
    cells = [c.strip() for c in line.split("|")]
    if not 2 <= len(cells) <= 6:
        return None
    age = next((i for i, c in enumerate(cells) if AGE.search(c) and NUMERIC.search(c)), None)
    dose = next((i for i in range(len(cells) - 1, -1, -1)
                 if DOSE.search(cells[i]) and i != age), None)
    if age is None or dose is None:
        return None
    return {"cells": cells, "age": age, "dose": dose}


chunks = []
with open(KB, encoding="utf-8") as f:
    for line in f:
        c = json.loads(line)
        if c["type"] == "directions":
            chunks.append(c)

stats = {}
headers, units, examples = Counter(), Counter(), []
freq = Counter()
by_ing = Counter()

for c in chunks:
    w = c["n_labels"]
    cls = form_class(c.get("forms", []))
    body = c["text"].split("\n", 1)[-1]
    rows = [l for l in body.split("\n") if "|" in l]
    for l in rows:
        if HEADER_WORDS.search(l) and not NUMERIC.search(l):
            headers[re.sub(r"\s+", " ", l.lower().replace("*", "")).strip()] += 1
    parsed = [r for r in (parse_row(l) for l in rows) if r]
    compact = [r for r in parsed if len(r["cells"][r["dose"]]) <= 40]
    has_table = len(compact) >= 3

    s = stats.setdefault(cls, {"chunks": 0, "table": 0, "w": 0, "w_table": 0})
    s["chunks"] += 1
    s["w"] += w
    if has_table:
        s["table"] += 1
        s["w_table"] += w
        by_ing[" + ".join(c["ingredients"])] += 1
        for r in compact:
            m = DOSE.search(r["cells"][r["dose"]])
            units[m.group(0).lower() if m else "?"] += 1
    elif cls == "liquid" and len(examples) < 6:
        examples.append((c["ingredients"], c.get("strengths", [])[:2], body[:350]))

    if EVERY.search(body):
        freq["every N hours"] += 1
    if MAXDAY.search(body):
        freq["max in 24 hours"] += 1
    if TIMES_DAY.search(body):
        freq["N times a day / once / twice daily"] += 1

print("=" * 90)
print(f"Directions chunks: {len(chunks)}")
print(f"{'form class':12} {'chunks':>7} {'with table':>11} {'% chunks':>9} {'% labels':>9}")
for cls, s in sorted(stats.items(), key=lambda kv: -kv[1]["chunks"]):
    print(f"{cls:12} {s['chunks']:7d} {s['table']:11d} "
          f"{100 * s['table'] / s['chunks']:8.0f}% {100 * s['w_table'] / max(s['w'], 1):8.0f}%")

print("\nTop 12 table header variants:")
for h, n in headers.most_common(12):
    print(f"  {n:4d} | {h[:90]}")

print("\nDose units in table rows:")
print("  ", dict(units.most_common(10)))

print("\nIngredients with a dosing table (top 15):")
for ing, n in by_ing.most_common(15):
    print(f"  {n:4d} | {ing}")

print("\nSentence patterns (number of chunks):")
for k, n in freq.items():
    print(f"  {n:5d} | {k}")

print("\nLiquid chunks WITHOUT a parsed table (examples):")
for ings, st, txt in examples:
    print("-" * 90)
    print(f"{' + '.join(ings)} | {st}")
    print(txt.replace("\n", " / "))