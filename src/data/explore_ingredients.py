import csv
import json
import re
from collections import Counter, defaultdict

from parse_labels import OUT_DIR

# كلمات في آخر اسم المادة نشيلها (هيدروكلوريد، سكسينات...)
TRAILING_SALTS = {
    "HYDROCHLORIDE", "HCL", "HYDROBROMIDE", "SUCCINATE", "MALEATE",
    "TARTRATE", "SULFATE", "MESYLATE", "FUMARATE",
    "MONOHYDRATE", "DIHYDRATE", "ANHYDROUS", "HYDRATE",
}


def canon(name):
    n = re.sub(r"\(.*?\)", " ", name.upper())
    n = re.sub(r"[^A-Z0-9 ]+", " ", n)
    tokens = n.split()
    while len(tokens) > 1 and tokens[-1] in TRAILING_SALTS:
        tokens.pop()
    return " ".join(tokens)


groups = []
with open(OUT_DIR / "labels_dedup.jsonl", encoding="utf-8") as f:
    for line in f:
        groups.append(json.loads(line))

stats = defaultdict(lambda: {"groups": 0, "labels": 0, "raw": Counter()})
single, multi = 0, 0
for g in groups:
    if len(g["active_ingredients"]) <= 1:
        single += 1
    else:
        multi += 1
    seen = set()
    for raw in g["active_ingredients"]:
        c = canon(raw)
        if not c:
            continue
        stats[c]["raw"][raw] += 1
        if c in seen:
            continue
        seen.add(c)
        stats[c]["groups"] += 1
        stats[c]["labels"] += g["n_labels"]

print("Groups:", len(groups), "| single-ingredient:", single, "| combos:", multi)
print("Unique canonical ingredient names:", len(stats))

ranked = sorted(stats.items(), key=lambda x: -x[1]["groups"])

print("\n===== Top 100 ingredients (appearing in N groups) =====")
for name, s in ranked[:100]:
    variants = ", ".join(v for v, _ in s["raw"].most_common(3))
    print(f"{s['groups']:5d} groups | {s['labels']:5d} labels | {name}   <- {variants[:70]}")

with open(OUT_DIR / "ingredient_stats.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["canonical", "groups", "labels", "raw_variants"])
    for name, s in ranked:
        w.writerow([name, s["groups"], s["labels"], "; ".join(s["raw"])])

purposes = Counter()
for g in groups:
    first = (g["purpose"] or "").split("\n")[0]
    p = " ".join(re.sub(r"[^a-z/ ]+", " ", first.lower()).split())[:50]
    purposes[p or "(empty)"] += 1

print("\n===== Top 40 purposes (first line) =====")
for p, n in purposes.most_common(40):
    print(f"{n:5d}  {p}")

print("\nSaved: data/processed/ingredient_stats.csv")