import json
import random
import re
from collections import Counter, defaultdict

from parse_labels import OUT_DIR

LINK = "https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid="

SAFETY_FIELDS = [
    "do_not_use", "ask_doctor", "ask_doctor_pharmacist", "when_using",
    "stop_use", "warnings", "pregnancy_breastfeeding", "keep_out_of_reach",
    "overdosage", "other_safety",
]

USES_SIM = 0.5   # لتقسيم الأدوية حسب الاستخدام (حب شباب / ثآليل / قشرة...)
TEXT_SIM = 0.8   # لدمج النصوص المتشابهة جداً
DIR_SIM = 0.9    # لدمج الجرعات المتشابهة

STOP = {"the", "a", "an", "and", "or", "of", "to", "in", "for", "if", "is",
        "are", "you", "your", "this", "that", "with", "as", "be", "may",
        "by", "on", "it"}
TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokens(text):
    return frozenset(w for w in TOKEN_RE.findall((text or "").lower()) if w not in STOP)


def similar(a, b, sim):
    small, big = sorted((len(a), len(b)))
    if big == 0 or small / big < sim:
        return False
    return len(a & b) / len(a | b) >= sim


def cluster(groups, field, sim):
    """يجمّع المجموعات اللي نص حقل معين فيها متشابه. بيرجع clusters مرتبة بالوزن."""
    items = []
    for g in groups:
        toks = tokens(g.get(field))
        if toks:
            items.append((g, toks))
    items.sort(key=lambda it: it[0].get("effective_time") or "", reverse=True)
    items.sort(key=lambda it: -it[0]["n_labels"])
    clusters = []
    for g, toks in items:
        for c in clusters:
            if similar(toks, c["toks"], sim):
                c["w"] += g["n_labels"]
                c["members"].append(g)
                break
        else:
            clusters.append({"w": g["n_labels"], "toks": toks, "leader": g, "members": [g]})
    clusters.sort(key=lambda c: -c["w"])
    return clusters


def consensus(groups, field):
    cl = cluster(groups, field, TEXT_SIM)
    if not cl:
        return None
    nonempty = sum(c["w"] for c in cl)
    total = sum(g["n_labels"] for g in groups)
    top = cl[0]
    return {
        "text": top["leader"][field],
        "source_setid": top["leader"]["setid"],
        "agreement": round(top["w"] / nonempty, 3),
        "coverage": round(nonempty / total, 3),
        "n_variants": len(cl),
        "alternatives": [
            {
                "share": round(c["w"] / nonempty, 3),
                "source_setid": c["leader"]["setid"],
                "text": c["leader"][field][:400],
            }
            for c in cl[1:3]
        ],
    }


def split_lines(text):
    out = []
    for line in (text or "").split("\n"):
        line = line.strip().lstrip("•").strip()
        if line:
            out.append(line)
    return out


def line_key(line):
    return " ".join(sorted(tokens(line)))


def extra_use_lines(groups, leader, min_share=0.1):
    """استخدامات مكتوبة في 10%+ من الـ labels ومش موجودة في النص الأساسي."""
    main = {line_key(l) for l in split_lines(leader["uses"])}
    total = sum(g["n_labels"] for g in groups if g.get("uses"))
    weight, example = Counter(), {}
    for g in groups:
        if not g.get("uses"):
            continue
        seen = set()
        for line in split_lines(g["uses"]):
            k = line_key(line)
            if not k or k in main or k in seen or line.endswith(":"):
                continue
            seen.add(k)
            weight[k] += g["n_labels"]
            example.setdefault(k, line)
    if not total:
        return []
    return [
        {"line": example[k], "share": round(w / total, 3)}
        for k, w in weight.most_common(8)
        if w / total >= min_share
    ]


def direction_variants(groups, limit=4):
    cl = cluster(groups, "directions", DIR_SIM)
    total = sum(c["w"] for c in cl) or 1
    out = []
    for c in cl[:limit]:
        lead = c["leader"]
        out.append({
            "share": round(c["w"] / total, 3),
            "n_labels": c["w"],
            "source_setid": lead["setid"],
            "title": lead["title"].replace("\n", " ")[:80],
            "strengths": sorted({f"{a['name']} {a['strength']}".strip()
                                 for p in lead["products"] for a in p["actives"]})[:4],
            "forms": sorted({p["form"].lower() for p in lead["products"] if p["form"]})[:3],
            "brands": lead["brand_names"][:3],
            "text": lead["directions"],
        })
    return out


def make_card(card_no, ings, category, members, uses_missing):
    total_w = sum(g["n_labels"] for g in members)
    forms, strengths, brands = Counter(), Counter(), Counter()
    for g in members:
        w = g["n_labels"]
        for form in {p["form"] for p in g["products"] if p["form"]}:
            forms[form.lower()] += w
        for s in {f"{a['name']} {a['strength']}".strip()
                  for p in g["products"] for a in p["actives"]}:
            strengths[s] += w
        for b in g["brand_names"]:
            brands[b] += w

    uses = None
    if not uses_missing:
        top = consensus(members, "uses")
        leader = next(g for g in members if g["setid"] == top["source_setid"])
        top["extra_lines"] = extra_use_lines(members, leader)
        uses = top

    sections = {}
    for field in SAFETY_FIELDS:
        c = consensus(members, field)
        if c:
            sections[field] = c

    return {
        "card_id": f"C{card_no:05d}",
        "ingredients": list(ings),
        "category": category,
        "n_groups": len(members),
        "n_labels": total_w,
        "uses_missing": uses_missing,
        "forms": [f for f, _ in forms.most_common(6)],
        "strengths": [s for s, _ in strengths.most_common(8)],
        "brands": [b for b, _ in brands.most_common(15)],
        "uses": uses,
        "sections": sections,
        "directions": direction_variants(members),
    }


def main():
    recs = []
    with open(OUT_DIR / "labels_scoped.jsonl", encoding="utf-8") as f:
        for line in f:
            recs.append(json.loads(line))

    profiles = defaultdict(list)
    for r in recs:
        profiles[(tuple(r["canonical_ingredients"]), r["category"])].append(r)

    cards = []
    n = 0
    for (ings, category), groups in profiles.items():
        parts = [(c["members"], False) for c in cluster(groups, "uses", USES_SIM)]
        no_uses = [g for g in groups if not g.get("uses")]
        if no_uses:
            parts.append((no_uses, True))
        for members, missing in parts:
            n += 1
            cards.append(make_card(n, ings, category, members, missing))

    cards.sort(key=lambda c: -c["n_labels"])
    with open(OUT_DIR / "cards.jsonl", "w", encoding="utf-8") as f:
        for c in cards:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")

    # ---------- تقرير ----------
    total = sum(c["n_labels"] for c in cards)
    big = [c for c in cards if c["n_labels"] >= 10]
    covered = sum(c["n_labels"] for c in cards if c["n_labels"] >= 3)
    print("===== Cards report =====")
    print("Profiles:", len(profiles), "| Cards:", len(cards),
          "| >=10 labels:", len(big), "| >=3 labels:", sum(c["n_labels"] >= 3 for c in cards))
    print(f"Labels covered by cards with >=3 labels: {covered}/{total} ({covered / total:.1%})")
    print("Cards with no 'uses' text:", sum(c["uses_missing"] for c in cards))

    print("\nAgreement on the most common text (cards with >=10 labels):")
    for field in ["warnings", "do_not_use", "ask_doctor", "stop_use"]:
        vals = [c["sections"][field]["agreement"] for c in big if field in c["sections"]]
        hi = sum(v >= 0.8 for v in vals)
        mid = sum(0.5 <= v < 0.8 for v in vals)
        lo = sum(v < 0.5 for v in vals)
        print(f"  {field:11} cards={len(vals):3d} | >=80%: {hi:3d} | 50-80%: {mid:3d} | <50%: {lo:3d}")
    vals = [c["uses"]["agreement"] for c in big if c["uses"]]
    print(f"  {'uses':11} cards={len(vals):3d} | >=80%: {sum(v >= 0.8 for v in vals):3d} "
          f"| 50-80%: {sum(0.5 <= v < 0.8 for v in vals):3d} | <50%: {sum(v < 0.5 for v in vals):3d}")

    for name in ("ACETAMINOPHEN", "SALICYLIC ACID", "IBUPROFEN", "DIPHENHYDRAMINE"):
        mine = [c for c in cards if c["ingredients"] == [name]]
        print(f"\n--- {name}: {len(mine)} cards (top 6) ---")
        for c in mine[:6]:
            if c["uses"]:
                first = c["uses"]["text"].replace("\n", " ")[:80]
                extras = len(c["uses"]["extra_lines"])
            else:
                first, extras = "(no uses text)", 0
            print(f"  {c['n_labels']:4d} labels | extras {extras} | {c['category'][:12]:12} | {first}")

    # ---------- ملف مراجعة يدوية ----------
    random.seed(33)
    pool = [c for c in cards if c["n_labels"] >= 20 and c["uses"]]
    lines = ["# Cards review (compare with the DailyMed page of each source)\n"]
    for c in random.sample(pool, min(6, len(pool))):
        lines.append(f"## {c['card_id']}: {', '.join(c['ingredients'])} | {c['category']}")
        lines.append(f"- labels: {c['n_labels']} | strengths: {'; '.join(c['strengths'][:4])}")
        lines.append(f"- brands: {', '.join(c['brands'][:6])}")
        u = c["uses"]
        lines.append(f"\n**uses** (agreement {u['agreement']:.0%}) source: {LINK}{u['source_setid']}\n")
        lines.append(u["text"])
        for ex in u["extra_lines"]:
            lines.append(f"\n(extra, {ex['share']:.0%} of labels): {ex['line']}")
        for field in ("do_not_use", "stop_use"):
            s = c["sections"].get(field)
            if s:
                lines.append(f"\n**{field}** (agreement {s['agreement']:.0%}) source: {LINK}{s['source_setid']}\n")
                lines.append(s["text"])
        for d in c["directions"][:2]:
            lines.append(f"\n**directions variant** ({d['share']:.0%}) {', '.join(d['strengths'])} | "
                         f"{', '.join(d['forms'])} source: {LINK}{d['source_setid']}\n")
            lines.append(d["text"])
        lines.append("\n---\n")
    (OUT_DIR / "cards_review.md").write_text("\n".join(lines), encoding="utf-8")
    print("\nSaved: cards.jsonl + cards_review.md")


if __name__ == "__main__":
    main()