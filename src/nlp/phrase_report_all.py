r"""تقرير تغطية الترجمة لكل الأقسام + قايمة الجمل الناقصة كاملة (من غير قطع).
الاستخدام:  python src\nlp\phrase_report_all.py [عدد الجمل لكل قسم، الافتراضي 40]
بيكتب data\nlp\for_translation.txt  (ابعتيه لي بـ Set-Clipboard)."""
import importlib
import json
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import phrase_lib as pl  # noqa: E402

ROOT = HERE.parents[1]
KB = ROOT / "data" / "processed" / "kb_chunks.jsonl"
OUT = ROOT / "data" / "nlp" / "for_translation.txt"
TOP = int(sys.argv[1]) if len(sys.argv) > 1 else 40
MIN_CHUNKS = 2
TYPES = ["pregnancy_breastfeeding", "overdosage", "keep_out_of_reach",
         "ask_doctor_pharmacist", "ask_doctor", "stop_use", "do_not_use",
         "when_using", "warnings", "other_safety", "uses"]


def load_table():
    table = {}
    names = sorted(p.stem for p in HERE.glob("phrases_ar*.py"))
    print("ملفات الترجمة:", ", ".join(names))
    for name in names:
        try:
            m = importlib.import_module(name)
        except Exception as e:  # noqa: BLE001
            print("تعذّر استيراد", name, "->", e)
            continue
        for v in vars(m).values():
            if (isinstance(v, dict) and len(v) > 20
                    and all(isinstance(k, str) and isinstance(x, str)
                            for k, x in list(v.items())[:5])):
                table.update(v)
    return table


table = load_table()
print("حجم جدول العبارات:", len(table))

total = Counter()
covered = Counter()
missing = {t: Counter() for t in TYPES}
n_chunks = Counter()

with open(KB, encoding="utf-8") as f:
    for line in f:
        c = json.loads(line)
        typ = c.get("chunk_type") or c.get("type")
        if typ not in missing:
            continue
        n_chunks[typ] += 1
        seen = set()
        for key, _nums, _drugs in pl.chunk_keys(c, typ):
            total[typ] += 1
            if key in table:
                covered[typ] += 1
            else:
                seen.add(key)
        for key in seen:
            missing[typ][key] += 1

print(f"\n{'section':26s}{'chunks':>8s}{'sentences covered':>20s}")
for t in TYPES:
    pct = covered[t] / total[t] * 100 if total[t] else 100
    print(f"{t:26s}{n_chunks[t]:8d}{pct:19.0f}%")

with open(OUT, "w", encoding="utf-8") as out:
    for t in TYPES:
        out.write(f"=== {t} ===\n")
        for key, cnt in missing[t].most_common(TOP):
            if cnt < MIN_CHUNKS:
                break
            out.write(f"{cnt} | {key[:260]}\n")
print("\nالجمل الناقصة (كاملة) اتحفظت في:", OUT)