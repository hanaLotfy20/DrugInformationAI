import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from phrase_lib import PLACEHOLDER, chunk_keys
from phrases_ar import PHRASES as BASE

try:
    from phrases_ar_more import MORE
except ImportError:
    MORE = {}

PHRASES = {**BASE, **MORE}

ROOT = Path(__file__).resolve().parents[2]
KB = ROOT / "data" / "processed" / "kb_chunks.jsonl"
OUT = ROOT / "data" / "nlp"
OUT.mkdir(parents=True, exist_ok=True)

DEFAULT = ["pregnancy_breastfeeding", "overdosage", "ask_doctor_pharmacist", "keep_out_of_reach"]
SECTIONS = sys.argv[1:] or DEFAULT

# ---------- فحص ملف الترجمة ----------
problems = []
for k, v in PHRASES.items():
    if not v.strip():
        problems.append(f"EMPTY       | {k[:90]}")
        continue
    if sorted(PLACEHOLDER.findall(k)) != sorted(PLACEHOLDER.findall(v)):
        problems.append(f"PLACEHOLDER | {k[:90]}  key={PLACEHOLDER.findall(k)} ar={PLACEHOLDER.findall(v)}")
    if re.search(r"[A-Za-z]", PLACEHOLDER.sub("", v)):
        problems.append(f"LATIN       | {k[:90]}")

print("=" * 90)
print(f"Phrases: {len(PHRASES)} (base {len(BASE)} + more {len(MORE)}) | problems: {len(problems)}")
for p in problems:
    print("  ", p)

# ---------- التغطية على الداتا الحقيقية ----------
by_type = defaultdict(list)
with open(KB, encoding="utf-8") as f:
    for line in f:
        c = json.loads(line)
        if c["type"] in SECTIONS:
            by_type[c["type"]].append(c)

print("\n" + "=" * 90)
print(f"{'section':26} {'labels fully covered':>21} {'sentences covered':>18}")
used = Counter()
for typ in SECTIONS:
    total = full = sent_total = sent_cov = 0
    missing = Counter()
    for c in by_type.get(typ, []):
        ks = chunk_keys(c, typ)
        if not ks:
            continue
        w = c["n_labels"]
        total += w
        if all(k in PHRASES for k, _, _ in ks):
            full += w
        for k, _, _ in ks:
            sent_total += w
            if k in PHRASES:
                sent_cov += w
                used[k] += w
            else:
                missing[k] += w
    print(f"{typ:26} {100 * full / max(total, 1):20.0f}% {100 * sent_cov / max(sent_total, 1):17.0f}%")
    lines = [f'    "{k}": "",   # {w}' for k, w in missing.most_common(200)]
    (OUT / f"uncovered_{typ}.txt").write_text("\n".join(lines), encoding="utf-8")
    print(f"   top uncovered in '{typ}':")
    for k, w in missing.most_common(10):
        print(f"     {w:6d} | {k[:100]}")

unused = [k for k in PHRASES if k not in used]
print(f"\nKeys in the files that matched NOTHING in these sections: {len(unused)} (طبيعي لو بتفحصي قسم واحد)")
print("Full uncovered lists saved in data/nlp/uncovered_<section>.txt")