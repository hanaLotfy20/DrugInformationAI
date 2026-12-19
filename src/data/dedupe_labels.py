import hashlib
import json
import re
from collections import Counter, defaultdict

from parse_labels import OUT_DIR

# الأقسام اللي بتحدد إن الـ labels متطابقة (بنستبعد التخزين والمكونات غير الفعالة وأرقام التليفون)
KEY_FIELDS = [
    "uses", "directions", "warnings", "do_not_use", "ask_doctor",
    "ask_doctor_pharmacist", "when_using", "stop_use",
    "pregnancy_breastfeeding", "other_safety", "overdosage",
]


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def content_key(rec):
    actives = sorted(
        {norm(a["name"]) + ":" + norm(a["strength"])
         for p in rec["products"] for a in p["actives"]}
    )
    forms = sorted({norm(p["form"]) for p in rec["products"]})
    parts = [
        "A=" + "|".join(actives),
        "F=" + "|".join(forms),
        "T=" + norm(rec["active_ingredient_text"]),
    ] + [f"{k}=" + norm(rec[k]) for k in KEY_FIELDS]
    return hashlib.sha1("\n".join(parts).encode("utf-8")).hexdigest()


def rank(rec):
    # أفضل نسخة: اللي فيها أكتر معلومات، وبعدين الأحدث
    return (rec["has_safety"], rec["has_uses"], rec["has_directions"],
            rec["effective_time"] or "")


def main():
    groups = defaultdict(list)
    total = 0
    with open(OUT_DIR / "labels_parsed.jsonl", encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            groups[content_key(rec)].append(rec)
            total += 1

    out_path = OUT_DIR / "labels_dedup.jsonl"
    sizes = []
    ingredient_groups = Counter()
    no_safety = 0
    biggest = []

    with open(out_path, "w", encoding="utf-8") as f:
        for i, (key, recs) in enumerate(sorted(groups.items()), start=1):
            best = max(recs, key=rank)
            out = dict(best)
            out["group_id"] = f"G{i:05d}"
            out["n_labels"] = len(recs)
            out["setids"] = sorted(r["setid"] for r in recs)
            out["brand_names"] = sorted(
                {p["name"].strip().lower() for r in recs for p in r["products"] if p["name"]}
            )
            out["labelers"] = sorted({r["labeler"] for r in recs if r["labeler"]})[:30]
            f.write(json.dumps(out, ensure_ascii=False) + "\n")

            sizes.append(len(recs))
            ingredient_groups[tuple(best["active_ingredients"])] += 1
            if not best["has_safety"]:
                no_safety += 1
            biggest.append((len(recs), best["title"].replace("\n", " ")[:60],
                            best["active_ingredients"]))

    print("===== Dedupe report =====")
    print("Labels in:", total)
    print("Unique content groups:", len(groups))
    print(f"Reduction: {1 - len(groups) / total:.1%}")
    print("\nGroup size distribution:")
    buckets = [("1 label", lambda n: n == 1), ("2-5", lambda n: 2 <= n <= 5),
               ("6-20", lambda n: 6 <= n <= 20), ("21+", lambda n: n > 20)]
    for name, cond in buckets:
        print(f"  {name:8}: {sum(1 for n in sizes if cond(n))} groups")
    print("\nTop 8 biggest groups:")
    for n, title, actives in sorted(biggest, reverse=True)[:8]:
        print(f"  {n:4d} labels | {title!r} | {actives}")
    print("\nGroups with no safety text:", no_safety)
    print("\nTop 15 active-ingredient combos by number of groups:")
    for combo, n in ingredient_groups.most_common(15):
        print(f"  {n:4d} | {', '.join(combo)[:80]}")
    print("\nSaved:", out_path)


if __name__ == "__main__":
    main()