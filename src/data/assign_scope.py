import csv
import json
import re
from collections import Counter

from drug_scope import (
    AUX, CORE, OUT_OF_SCOPE_PURPOSE, PRIORITY,
    canon, purpose_categories, purpose_text,
)
from parse_labels import OUT_DIR


def main():
    groups = []
    with open(OUT_DIR / "labels_dedup.jsonl", encoding="utf-8") as f:
        for line in f:
            groups.append(json.loads(line))

    kept, excluded = [], []
    reason_count = Counter()
    foreign_groups = Counter()
    method_count = Counter()
    overridden = []
    purpose_unusual = []
    ambiguous = []

    for g in groups:
        text = purpose_text(g)
        uses_text = (g.get("uses") or "")[:300].lower()
        ings = sorted({canon(a) for a in g["active_ingredients"] if canon(a)})

        # DIMETHICONE في أدوية الغازات = simethicone
        if "DIMETHICONE" in ings and re.search(r"\bgas\b|bloat", text + " " + uses_text):
            ings = sorted({"SIMETHICONE" if i == "DIMETHICONE" else i for i in ings})

        core = [i for i in ings if i in CORE]
        foreign = [i for i in ings if i not in CORE and i not in AUX]

        reason = None
        if not ings:
            reason = "no active ingredient"
        elif foreign:
            reason = "foreign ingredient"
        elif not core:
            reason = "only auxiliary ingredients"
        elif OUT_OF_SCOPE_PURPOSE.search(text):
            reason = "out-of-scope purpose (genital/vaginal)"

        title = g["title"].replace("\n", " ")[:80]

        if reason:
            reason_count[reason] += 1
            for i in foreign:
                foreign_groups[i] += 1
            excluded.append([g["group_id"], title, g["n_labels"], "; ".join(ings), reason])
            continue

        allowed = []
        for i in core:
            for c in CORE[i]:
                if c not in allowed:
                    allowed.append(c)

        cats = purpose_categories(text) or purpose_categories(uses_text)
        pcat = cats[0] if cats else None

        if pcat and (pcat in allowed or len(allowed) > 1):
            cat, method = pcat, "purpose"
            if pcat not in allowed:
                purpose_unusual.append((title, ings, pcat, text[:50]))
        elif len(allowed) == 1:
            cat, method = allowed[0], "ingredient"
            if pcat:
                overridden.append((title, ings, pcat, cat))
        elif len(core) == 1:
            cat, method = CORE[core[0]][0], "ingredient default"
        else:
            cat, method = next(c for c in PRIORITY if c in allowed), "priority"

        if method in ("ingredient default", "priority"):
            ambiguous.append((title, ings, cat, text[:50]))

        method_count[method] += 1
        rec = dict(g)
        rec["canonical_ingredients"] = ings
        rec["core_ingredients"] = core
        rec["category"] = cat
        rec["categories_all"] = list(dict.fromkeys([cat] + cats))
        rec["category_method"] = method
        rec["purpose_clean"] = text[:200]
        kept.append(rec)

    with open(OUT_DIR / "labels_scoped.jsonl", "w", encoding="utf-8") as f:
        for rec in kept:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    with open(OUT_DIR / "excluded_groups.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["group_id", "title", "n_labels", "ingredients", "reason"])
        w.writerows(excluded)

    print("===== Scope report =====")
    print("Groups total:", len(groups), "| in scope:", len(kept), "| excluded:", len(excluded))
    print("\nExclusion reasons:")
    for r, n in reason_count.most_common():
        print(f"  {n:5d}  {r}")

    cat_groups, cat_labels = Counter(), Counter()
    for rec in kept:
        cat_groups[rec["category"]] += 1
        cat_labels[rec["category"]] += rec["n_labels"]
    print("\nIn scope by primary category (groups | original labels):")
    for cat, n in cat_groups.most_common():
        print(f"  {n:5d} | {cat_labels[cat]:5d}  {cat}")
    print("Groups with more than one category:",
          sum(1 for r in kept if len(r["categories_all"]) > 1))

    print("\nCategory decided by:", dict(method_count))

    print(f"\nPurpose ignored because ingredient has a single category: {len(overridden)}")
    for title, ings, pcat, cat in overridden[:6]:
        print(f"   {title!r} | {ings} | purpose says {pcat} | we chose {cat}")

    print(f"\nPurpose outside the ingredient's usual categories (trusted): {len(purpose_unusual)}")
    for title, ings, pcat, text in purpose_unusual[:6]:
        print(f"   {title!r} | {ings} | -> {pcat} | purpose: {text!r}")

    print(f"\nAmbiguous cases (sample of 6 of {len(ambiguous)}):")
    for title, ings, cat, text in ambiguous[:6]:
        print(f"   {title!r} | {ings} | -> {cat} | purpose: {text!r}")

    print("\nTop 40 FOREIGN ingredients that caused exclusion (groups):")
    for i, n in foreign_groups.most_common(40):
        print(f"  {n:5d}  {i}")

    print("\nDistinct core-ingredient sets (drug profiles):",
          len({tuple(r['core_ingredients']) for r in kept}))
    print("Distinct core ingredients used:",
          len({i for r in kept for i in r['core_ingredients']}))
    print("\nSaved: labels_scoped.jsonl + excluded_groups.csv")


if __name__ == "__main__":
    main()