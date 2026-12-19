import json
import re
import statistics
from collections import Counter, defaultdict

from build_cards import USES_SIM, cluster, line_key, make_card, split_lines
from drug_scope import CORE
from parse_labels import OUT_DIR

LINK = "https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid="
MIN_LABELS = 3          # أقل عدد labels عشان البطاقة تدخل
MAX_CHARS = 1500        # أقصى طول للـ chunk
MIN_EXTRA_SHARE = 0.15  # سطر تحذير موجود في 15%+ من الـ labels يتضاف

DIRECTION_LIKE = re.compile(
    r"^(apply|take|shake|mix|rinse|spray|massage|wash|adults?|children|do not|swallow|chew|"
    r"directions?)\b", re.I)

TITLES = {
    "uses": "Uses",
    "directions": "Directions (dosage)",
    "do_not_use": "Do not use",
    "ask_doctor": "Ask a doctor before use if",
    "ask_doctor_pharmacist": "Ask a doctor or pharmacist before use if you are taking (drug interactions)",
    "when_using": "When using this product",
    "stop_use": "Stop use and ask a doctor if",
    "warnings": "Warnings",
    "pregnancy_breastfeeding": "If pregnant or breast-feeding",
    "keep_out_of_reach": "Keep out of reach of children / overdose",
    "overdosage": "Overdose",
    "other_safety": "Other safety information",
}
SAFETY = [
    "do_not_use", "ask_doctor", "ask_doctor_pharmacist", "when_using",
    "stop_use", "warnings", "pregnancy_breastfeeding", "keep_out_of_reach",
    "overdosage", "other_safety",
]


def extra_lines(members, field, base_text):
    """أسطر موجودة في نسبة كبيرة من الـ labels ومش موجودة في النص الأساسي."""
    have = [g for g in members if g.get(field)]
    total = sum(g["n_labels"] for g in have)
    if not total:
        return []
    base = {line_key(l) for l in split_lines(base_text)}
    weight, example = Counter(), {}
    for g in have:
        seen = set()
        for line in split_lines(g[field]):
            k = line_key(line)
            if not k or k in base or k in seen:
                continue
            seen.add(k)
            weight[k] += g["n_labels"]
            example.setdefault(k, line)
    return [
        (example[k], w / total)
        for k, w in weight.most_common(12)
        if w / total >= MIN_EXTRA_SHARE
    ]


def split_body(text, limit=MAX_CHARS):
    if len(text) <= limit:
        return [text]
    parts, cur = [], ""
    for line in text.split("\n"):
        if cur and len(cur) + len(line) + 1 > limit:
            parts.append(cur)
            cur = line
        else:
            cur = f"{cur}\n{line}" if cur else line
    if cur:
        parts.append(cur)
    return parts


def main():
    recs = []
    with open(OUT_DIR / "labels_scoped.jsonl", encoding="utf-8") as f:
        for line in f:
            recs.append(json.loads(line))

    profiles = defaultdict(list)
    for r in recs:
        profiles[(tuple(r["canonical_ingredients"]), r["category"])].append(r)

    # نعيد بناء البطاقات بنفس الترتيب عشان نحتفظ بالأعضاء (نحتاجهم للأسطر الإضافية)
    pairs, n = [], 0
    for (ings, category), groups in profiles.items():
        parts = [(c["members"], False) for c in cluster(groups, "uses", USES_SIM)]
        no_uses = [g for g in groups if not g.get("uses")]
        if no_uses:
            parts.append((no_uses, True))
        for members, missing in parts:
            n += 1
            pairs.append((make_card(n, ings, category, members, missing), members))

    # اختيار البطاقات
    by_ings = defaultdict(list)
    for card, members in pairs:
        by_ings[tuple(card["ingredients"])].append((card, members))
    kept = []
    for ings, lst in by_ings.items():
        good = [x for x in lst if x[0]["n_labels"] >= MIN_LABELS]
        kept += good if good else [max(lst, key=lambda x: x[0]["n_labels"])]
    kept.sort(key=lambda x: -x[0]["n_labels"])

    chunks = []
    counter = 0
    skipped_uses = 0

    def add(card, ctype, header, body, source, agreement=None, share=None, extra=None):
        nonlocal counter
        for i, part in enumerate(split_body(body)):
            counter += 1
            chunks.append({
                "chunk_id": f"K{counter:06d}",
                "card_id": card["card_id"],
                "type": ctype,
                "part": i,
                "text": f"[{header}]\n{part}",
                "ingredients": card["ingredients"],
                "category": card["category"],
                "strengths": card["strengths"][:4],
                "brands": card["brands"][:10],
                "forms": card["forms"][:4],
                "n_labels": card["n_labels"],
                "reliable": card["n_labels"] >= MIN_LABELS,
                "source_setid": source,
                "agreement": agreement,
                "share": share,
                **(extra or {}),
            })

    for card, members in kept:
        name = " + ".join(i.title() for i in card["ingredients"])
        strengths = "; ".join(card["strengths"][:3])
        base_header = f"{name} | {strengths} | {card['category']}"

        # 1) بطاقة تعريف
        purposes = Counter(g.get("purpose_clean", "")[:80] for g in members if g.get("purpose_clean"))
        purpose = purposes.most_common(1)[0][0] if purposes else ""
        ident = (
            f"{name}. Category: {card['category']}. "
            f"Active ingredients and strengths: {'; '.join(card['strengths'][:6])}. "
            f"Dosage forms: {', '.join(card['forms'][:4])}. "
            f"Brand names seen on labels: {', '.join(card['brands'][:10])}. "
            f"Purpose: {purpose}."
        )
        top_member = max(members, key=lambda g: g["n_labels"])
        add(card, "identity", f"{base_header} | Overview", ident, top_member["setid"])

        # 2) الاستخدامات (نتخطى لو النص في الحقيقة جرعة)
        u = card["uses"]
        if u:
            if DIRECTION_LIKE.search(u["text"].lstrip("•■♦ \n").strip()):
                skipped_uses += 1
            else:
                body = u["text"]
                if u["extra_lines"]:
                    body += "\n\nAlso listed in some versions of this label:\n" + "\n".join(
                        f"• {e['line']}" for e in u["extra_lines"])
                add(card, "uses", f"{base_header} | Uses", body, u["source_setid"],
                    agreement=u["agreement"])

        # 3) الجرعات: chunk لكل متغير
        for i, d in enumerate(card["directions"]):
            if d["share"] < 0.05 and i > 0:
                continue
            dh = (f"{name} | {'; '.join(d['strengths'])} | {', '.join(d['forms'])} | "
                  f"Directions (dosage) for this specific product")
            add(card, "directions", dh, d["text"], d["source_setid"], share=d["share"],
                extra={"strengths": d["strengths"], "forms": d["forms"], "variant": i})

        # 4) أقسام الأمان (النص الأساسي + الأسطر الإضافية)
        for field in SAFETY:
            sec = card["sections"].get(field)
            if not sec:
                continue
            body = sec["text"]
            extras = extra_lines(members, field, body)
            if extras:
                body += "\n\nAlso found in other versions of this label:\n" + "\n".join(
                    f"• {line} ({share:.0%} of labels)" for line, share in extras)
            add(card, field, f"{base_header} | {TITLES[field]}", body,
                sec["source_setid"], agreement=sec["agreement"])

    with open(OUT_DIR / "kb_chunks.jsonl", "w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")

    # ---------- تقرير ----------
    lens = [len(c["text"]) for c in chunks]
    labels_cov = sum(c["n_labels"] for c, _ in kept)
    print("===== KB report =====")
    print("Cards total:", len(pairs), "| kept:", len(kept),
          "| labels behind kept cards:", labels_cov)
    print("Chunks:", len(chunks))
    print("Uses chunks skipped (text looked like directions):", skipped_uses)
    print("Chunk length: avg %d | median %d | max %d | >%d chars: %d" % (
        statistics.mean(lens), statistics.median(lens), max(lens), MAX_CHARS,
        sum(l > MAX_CHARS + 200 for l in lens)))
    print("\nChunks by type:")
    for t, k in Counter(c["type"] for c in chunks).most_common():
        print(f"  {k:6d}  {t}")

    present = {i for card, _ in kept for i in card["ingredients"]}
    missing = sorted(set(CORE) - present)
    print("\nCore ingredients with NO card in the KB:", missing or "none")
    print("Distinct ingredient sets in KB:", len({tuple(c['ingredients']) for c in chunks}))

    # ---------- معاينة يدوية ----------
    wanted = ["ACETAMINOPHEN", "IBUPROFEN", "LORATADINE"]
    lines = ["# KB preview (compare with the source label pages)\n"]
    for w in wanted:
        card = next((c for c, _ in kept if c["ingredients"] == [w]), None)
        if not card:
            continue
        lines.append(f"# {w} | {card['card_id']} | {card['n_labels']} labels\n")
        for c in chunks:
            if c["card_id"] == card["card_id"]:
                lines.append(f"### {c['type']} (part {c['part']}) | source: {LINK}{c['source_setid']}\n")
                lines.append(c["text"] + "\n")
        lines.append("\n---\n")
    (OUT_DIR / "kb_preview.md").write_text("\n".join(lines), encoding="utf-8")
    print("\nSaved: kb_chunks.jsonl + kb_preview.md")


if __name__ == "__main__":
    main()