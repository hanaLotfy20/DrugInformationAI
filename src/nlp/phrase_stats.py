import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KB = ROOT / "data" / "processed" / "kb_chunks.jsonl"
OUT_DIR = ROOT / "data" / "nlp"
OUT_DIR.mkdir(parents=True, exist_ok=True)

TYPES = [
    "uses", "do_not_use", "ask_doctor", "ask_doctor_pharmacist", "when_using",
    "stop_use", "warnings", "pregnancy_breastfeeding", "keep_out_of_reach",
    "overdosage", "other_safety",
]

SPLIT = re.compile(r"\n|[•■♦●▪◦]")
MARKER = re.compile(r"^also (listed|found) in other versions of this label$")
PCT = re.compile(r"\s*\(\d+% of labels\)\s*$")
CUTS = (100, 200, 400, 800, 1600)


def norm_line(s):
    s = s.replace("’", "'").replace("“", '"').replace("”", '"')
    s = PCT.sub("", s.strip())
    s = " ".join(s.split())
    return s.strip(" .;:,-–—*").lower()


def lines_of(chunk):
    body = chunk["text"].split("\n", 1)[-1]
    out = []
    for part in SPLIT.split(body):
        n = norm_line(part)
        if len(n) < 2 or MARKER.match(n):
            continue
        out.append(n)
    return list(dict.fromkeys(out))


chunks_by_type = defaultdict(list)
with open(KB, encoding="utf-8") as f:
    for line in f:
        c = json.loads(line)
        if c["type"] in TYPES:
            chunks_by_type[c["type"]].append(c)

rows = []
print("=" * 100)
print(f"{'section':26} {'chunks':>6} {'distinct':>8} {'for80%':>7} | "
      + " ".join(f"top{n:>4}" for n in CUTS) + "   (% of labels fully covered)")
print("=" * 100)

uses_ranked = []
for t in TYPES:
    chunks = chunks_by_type.get(t, [])
    if not chunks:
        continue
    weight, nchunks, per_chunk = Counter(), Counter(), []
    for c in chunks:
        ls = lines_of(c)
        per_chunk.append((c["n_labels"], ls))
        for l in ls:
            weight[l] += c["n_labels"]
            nchunks[l] += 1
    ranked = [l for l, _ in weight.most_common()]
    rank = {l: i for i, l in enumerate(ranked)}

    total_w, cum, for80 = sum(weight.values()), 0, None
    for i, l in enumerate(ranked, start=1):
        cum += weight[l]
        if for80 is None and cum >= 0.8 * total_w:
            for80 = i

    usable = [(w, ls) for w, ls in per_chunk if ls]
    base = sum(w for w, _ in usable) or 1
    covs = []
    for n in CUTS:
        ok = sum(w for w, ls in usable if max(rank[l] for l in ls) < n)
        covs.append(100 * ok / base)

    print(f"{t:26} {len(chunks):6d} {len(ranked):8d} {for80:7d} | "
          + " ".join(f"{c:7.0f}" for c in covs))

    for i, l in enumerate(ranked[:1600], start=1):
        rows.append([t, i, l, weight[l], nchunks[l]])
    if t == "uses":
        uses_ranked = [(l, weight[l]) for l in ranked]

with open(OUT_DIR / "phrases_all.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["type", "rank", "line", "label_weight", "chunks"])
    w.writerows(rows)

print("\nTop 120 'uses' lines (weight = number of labels):")
for i, (l, w) in enumerate(uses_ranked[:120], start=1):
    print(f"{i:4d} | {w:5d} | {l[:110]}")
print("\nSaved: data/nlp/phrases_all.csv")