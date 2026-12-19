import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KB = ROOT / "data" / "processed" / "kb_chunks.jsonl"
OUT = ROOT / "data" / "nlp"
OUT.mkdir(parents=True, exist_ok=True)

TYPES = [
    "pregnancy_breastfeeding", "overdosage", "ask_doctor_pharmacist",
    "keep_out_of_reach", "directions", "uses", "do_not_use", "ask_doctor",
    "stop_use", "when_using", "warnings", "other_safety",
]
CODE = {
    "pregnancy_breastfeeding": "preg", "overdosage": "over",
    "ask_doctor_pharmacist": "pharm", "keep_out_of_reach": "keep",
    "directions": "dir", "uses": "uses", "do_not_use": "dnu",
    "ask_doctor": "askdr", "stop_use": "stop", "when_using": "when",
    "warnings": "warn", "other_safety": "othr",
}
PHASE1_CAP = {
    "pregnancy_breastfeeding": 120, "overdosage": 60, "ask_doctor_pharmacist": 150,
    "keep_out_of_reach": 120, "directions": 250,
}

SPLIT = re.compile(r"\n|[•■♦●▪◦]")
MARKER = re.compile(r"^also (listed|found) in (some|other) versions of this label$")
PCT = re.compile(r"\s*\(\d+% of labels\)\s*$")
NUM = re.compile(r"\d+\s+\d+/\d+|\d+/\d+|\d+(?:[.,]\d+)?")
HEADERS = {"uses", "use", "directions", "direction", "warnings", "warning",
           "drug facts", "other information"}
AUDIENCE = re.compile(
    r"^(adults?|children|child|infants?|teens?|age|ages|persons?|for|under|over)\b", re.I)
CUTS = (100, 200, 400, 800)


def norm_line(s):
    s = s.replace("’", "'").replace("“", '"').replace("”", '"')
    s = PCT.sub("", s.strip())
    s = " ".join(s.split())
    return s.strip(" .;:,-–—*").lower()


def numerize(s):
    nums = []

    def repl(m):
        nums.append(m.group(0))
        return "{%d}" % len(nums)

    return NUM.sub(repl, s), nums


def raw_lines(chunk):
    body = chunk["text"].split("\n", 1)[-1]
    parts = [p.strip() for p in SPLIT.split(body)]
    parts = [p for p in parts if p]
    out, i = [], 0
    while i < len(parts):          # نلزق الجمل المقطّعة (أقواس مش متقفلة)
        cur, j = parts[i], i
        while cur.count("(") > cur.count(")") and j + 1 < len(parts) and j - i < 3:
            j += 1
            cur += " " + parts[j]
        out.append(cur)
        i = j + 1
    return out


def units_of(line, typ):
    if typ != "directions":
        return [line]
    cells = [c.strip() for c in line.split(" | ")] if " | " in line else [line]
    units = []
    for c in cells:
        if ":" in c:
            left, right = c.split(":", 1)
            if len(left) <= 70 and AUDIENCE.match(left.strip()) and right.strip():
                units += [left.strip(), right.strip()]
                continue
        units.append(c)
    return units


def keys_of(chunk, typ):
    keys = {}
    for line in raw_lines(chunk):
        for u in units_of(line, typ):
            n = norm_line(u)
            if len(n) < 2 or MARKER.match(n) or n in HEADERS:
                continue
            tmpl, _ = numerize(n)
            keys.setdefault(tmpl, n)      # القالب + مثال بأرقامه الحقيقية
    return keys


by_type = defaultdict(list)
with open(KB, encoding="utf-8") as f:
    for line in f:
        c = json.loads(line)
        if c["type"] in TYPES:
            by_type[c["type"]].append(c)

print("=" * 104)
print(f"{'section':26} {'chunks':>6} {'distinct':>8} | lines for 80% / 90% / 95% | "
      + " ".join(f"top{n:>3}" for n in CUTS) + "  (% labels fully covered)")
print("=" * 104)

phase1_lines = []
for typ in TYPES:
    chunks = by_type.get(typ, [])
    if not chunks:
        continue
    weight, nch, example, per_chunk = Counter(), Counter(), {}, []
    for c in chunks:
        ks = keys_of(c, typ)
        per_chunk.append((c["n_labels"], list(ks)))
        for k, ex in ks.items():
            weight[k] += c["n_labels"]
            nch[k] += 1
            example.setdefault(k, ex)
    ranked = [k for k, _ in weight.most_common()]
    rank = {k: i for i, k in enumerate(ranked)}

    total, cum, marks = sum(weight.values()), 0, {}
    for i, k in enumerate(ranked, start=1):
        cum += weight[k]
        for p in (80, 90, 95):
            if p not in marks and cum >= p / 100 * total:
                marks[p] = i
    usable = [(w, ks) for w, ks in per_chunk if ks]
    base = sum(w for w, _ in usable) or 1
    covs = [100 * sum(w for w, ks in usable if max(rank[k] for k in ks) < n) / base for n in CUTS]
    print(f"{typ:26} {len(chunks):6d} {len(ranked):8d} | "
          f"{marks.get(80, 0):9d} {marks.get(90, 0):6d} {marks.get(95, 0):6d} | "
          + " ".join(f"{c:6.0f}" for c in covs))

    top = ranked[: max(marks.get(95, 100), 100)][:600]
    with open(OUT / f"translate_{typ}.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["id", "kind", "english_template", "example", "weight", "arabic"])
        for i, k in enumerate(top, start=1):
            w.writerow([f"{CODE[typ]}-{i:04d}", "", k, example[k], weight[k], ""])
    if typ in PHASE1_CAP:
        for i, k in enumerate(ranked[: PHASE1_CAP[typ]], start=1):
            phase1_lines.append(f"{CODE[typ]}-{i:04d} | {weight[k]} | {k}")

(OUT / "phase1_to_translate.txt").write_text("\n".join(phase1_lines), encoding="utf-8")
print(f"\nPhase-1 lines: {len(phase1_lines)}  ->  data/nlp/phase1_to_translate.txt")
print("All sections saved as data/nlp/translate_<section>.csv")