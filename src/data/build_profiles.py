import json
import random
import re
from collections import Counter, defaultdict

from parse_labels import OUT_DIR

LINK = "https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid="
SIM = 0.8  # أقل تشابه عشان نعتبر نصين "نفس الكلام"

CONSENSUS_FIELDS = [
    "uses", "do_not_use", "ask_doctor", "ask_doctor_pharmacist",
    "when_using", "stop_use", "warnings", "pregnancy_breastfeeding",
    "keep_out_of_reach", "overdosage", "other_safety",
]

STOP = {"the", "a", "an", "and", "or", "of", "to", "in", "for", "if", "is",
        "are", "you", "your", "this", "that", "with", "as", "be", "may",
        "by", "on", "it"}
TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokens(text):
    return frozenset(w for w in TOKEN_RE.findall((text or "").lower()) if w not in STOP)


def consensus(groups, field):
    items = []
    for g in groups:
        toks = tokens(g.get(field))
        if toks:
            items.append((g, toks))
    if not items:
        return None

    # الأكتر عدد labels أولاً، وعند التعادل الأحدث
    items.sort(key=lambda it: it[0].get("effective_time") or "", reverse=True)
    items.sort(key=lambda it: -it[0]["n_labels"])

    clusters = []
    for g, toks in items:
        placed = False
        for c in clusters:
            lt = c["toks"]
            small, big = sorted((len(toks), len(lt)))
            if small / big < SIM:
                continue
            if len(toks & lt) / len(toks | lt) >= SIM:
                c["w"] += g["n_labels"]
                placed = True
                break
        if not placed:
            clusters.append({"toks": toks, "w": g["n_labels"], "leader": g})

    clusters.sort(key=lambda c: -c["w"])
    nonempty_w = sum(c["w"] for c in clusters)
    total_w = sum(g["n_labels"] for g in groups)
    top = clusters[0]
    return {
        "text": top["leader"][field],
        "source_setid": top["leader"]["setid"],
        "agreement": round(top["w"] / nonempty_w, 3),
        "coverage": round(nonempty_w / total_w, 3),
        "n_variants": len(clusters),
        "alternatives": [
            {
                "share": round(c["w"] / nonempty_w, 3),
                "source_setid": c["leader"]["setid"],
                "text": c["leader"][field][:300],
            }
            for c in clusters[1:3]
        ],
    }


def main():
    recs = []
    with open(OUT_DIR / "labels_scoped.jsonl", encoding="utf-8") as f:
        for line in f:
            recs.append(json.loads(line))

    # profile = مجموعة المواد + الفئة
    by_key = defaultdict(list)
    for r in recs:
        by_key[(tuple(r["canonical_ingredients"]), r["category"])].append(r)

    ordered = sorted(by_key.items(), key=lambda kv: -sum(g["n_labels"] for g in kv[1]))

    profiles = []
    for i, ((ings, category), groups) in enumerate(ordered, start=1):
        total_w = sum(g["n_labels"] for g in groups)
        forms, strengths, brands = Counter(), Counter(), Counter()
        for g in groups:
            w = g["n_labels"]
            for form in {p["form"] for p in g["products"] if p["form"]}:
                forms[form.lower()] += w
            for s in {f"{a['name']} {a['strength']}".strip()
                      for p in g["products"] for a in p["actives"]}:
                strengths[s] += w
            for b in g["brand_names"]:
                brands[b] += w

        sections = {}
        for field in CONSENSUS_FIELDS:
            c = consensus(groups, field)
            if c:
                sections[field] = c

        profiles.append({
            "profile_id": f"P{i:04d}",
            "ingredients": list(ings),
            "category": category,
            "n_groups": len(groups),
            "n_labels": total_w,
            "forms": [f for f, _ in forms.most_common(6)],
            "strengths": [s for s, _ in strengths.most_common(8)],
            "brands": [b for b, _ in brands.most_common(15)],
            "sections": sections,
        })

    with open(OUT_DIR / "profiles.jsonl", "w", encoding="utf-8") as f:
        for p in profiles:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")

    # ---------- تقرير ----------
    big = [p for p in profiles if p["n_labels"] >= 10]
    big50 = [p for p in profiles if p["n_labels"] >= 50]
    covered = sum(p["n_labels"] for p in big)
    total = sum(p["n_labels"] for p in profiles)
    print("===== Profiles report (similarity >= %.0f%%) =====" % (SIM * 100))
    print("Profiles:", len(profiles), "| >=10 labels:", len(big), "| >=50 labels:", len(big50))
    print(f"Labels covered by profiles with >=10 labels: {covered}/{total} ({covered / total:.1%})")

    print("\nAgreement on the most common text (profiles with >=10 labels):")
    for field in ["uses", "warnings", "do_not_use", "ask_doctor", "stop_use"]:
        vals = [p["sections"][field]["agreement"] for p in big if field in p["sections"]]
        hi = sum(v >= 0.8 for v in vals)
        mid = sum(0.5 <= v < 0.8 for v in vals)
        lo = sum(v < 0.5 for v in vals)
        print(f"  {field:11} profiles={len(vals):3d} | >=80%: {hi:3d} | 50-80%: {mid:3d} | <50%: {lo:3d}")

    print("\nTop 12 profiles by number of labels:")
    for p in profiles[:12]:
        ag = p["sections"].get("uses", {}).get("agreement", 0)
        print(f"  {p['n_labels']:5d} labels | {p['n_groups']:4d} groups | uses agreement {ag:.0%} "
              f"| {', '.join(p['ingredients'])[:45]} | {p['category']}")

    print("\nBig profiles (>=50 labels) with the LOWEST agreement on 'uses':")
    low = sorted(
        (p for p in big50 if "uses" in p["sections"]),
        key=lambda p: p["sections"]["uses"]["agreement"],
    )[:8]
    for p in low:
        s = p["sections"]["uses"]
        print(f"  {s['agreement']:.0%} agreement | {s['n_variants']:4d} variants | "
              f"{p['n_labels']:5d} labels | {', '.join(p['ingredients'])[:45]} | {p['category']}")

    # تشخيص: إيه بالظبط اللي بيختلف في الاستخدامات عند acetaminophen؟
    target = next((p for p in profiles if p["ingredients"] == ["ACETAMINOPHEN"]), None)
    if target and "uses" in target["sections"]:
        s = target["sections"]["uses"]
        print("\n--- DIAGNOSTIC: ACETAMINOPHEN 'uses' top variants ---")
        print(f"[{s['agreement']:.0%}] {s['text'][:260]!r}")
        for alt in s["alternatives"]:
            print(f"[{alt['share']:.0%}] {alt['text'][:260]!r}")

    # ---------- ملف المراجعة اليدوية ----------
    random.seed(21)
    pool = [p for p in profiles if p["n_labels"] >= 30 and "uses" in p["sections"]]
    lines = ["# Profile review (compare each one with the DailyMed page)\n"]
    for p in random.sample(pool, min(8, len(pool))):
        lines.append(f"## {p['profile_id']}: {', '.join(p['ingredients'])}")
        lines.append(f"- labels: {p['n_labels']} | groups: {p['n_groups']} | category: {p['category']}")
        lines.append(f"- strengths: {'; '.join(p['strengths'][:5])}")
        lines.append(f"- brands: {', '.join(p['brands'][:8])}")
        for field in ["uses", "do_not_use", "stop_use", "ask_doctor_pharmacist"]:
            sec = p["sections"].get(field)
            if sec:
                lines.append(
                    f"\n**{field}** (agreement {sec['agreement']:.0%}) "
                    f"source: {LINK}{sec['source_setid']}\n"
                )
                lines.append(sec["text"])
        lines.append("\n---\n")
    (OUT_DIR / "profile_review.md").write_text("\n".join(lines), encoding="utf-8")

    print("\nSaved: profiles.jsonl + profile_review.md")


if __name__ == "__main__":
    main()