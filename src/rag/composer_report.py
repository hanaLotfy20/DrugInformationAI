r"""python src\rag\composer_report.py
بيقيس: كام chunk من نوع uses كل جمله مترجمة (يعني المُركِّب يقدر يجاوب منه)،
وبيكتب الجمل الناقصة بالترتيب في data\nlp\uses_missing.txt"""
import json
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import composer as C  # noqa: E402
import phrase_lib as pl  # noqa: E402

ROOT = HERE.parents[1]
table = C.get_table()
total = ok = 0
miss = Counter()
with open(ROOT / "data" / "processed" / "kb_chunks.jsonl", encoding="utf-8") as f:
    for line in f:
        c = json.loads(line)
        if c["type"] != "uses":
            continue
        total += 1
        bad = []
        for ln in pl.raw_lines(c["text"].split("\n", 1)[-1]):
            for unit in pl.units_of(ln, "uses"):
                s = pl.clean_basic(unit)
                if not s:
                    continue
                for part in pl.SENT.split(s):
                    if C.tr_part(part, table) is None:
                        bad.append(pl.make_key(part)[0])
        if bad:
            miss.update(set(bad))
        else:
            ok += 1

print(f"جدول الترجمات: {len(table)} | chunks استخدامات: {total} | قابلة للتركيب بالكامل: {ok} ({ok / total * 100:.0f}%)")
out = ROOT / "data" / "nlp" / "uses_missing.txt"
out.write_text("\n".join(f"{n} | {k[:260]}" for k, n in miss.most_common(120)), encoding="utf-8")
print("الجمل الناقصة (الأكتر تكراراً أولاً):", out)