import csv
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

from tqdm import tqdm

ROOT = Path(__file__).resolve().parents[2]
XML_DIR = ROOT / "data" / "raw" / "xml"
OUT_DIR = ROOT / "data" / "processed"
OUT_DIR.mkdir(parents=True, exist_ok=True)

NS_URI = "urn:hl7-org:v3"
NS = {"h": NS_URI}
SECTION_TAG = f"{{{NS_URI}}}section"
PRODUCT_TAGS = [
    ("manufacturedProduct", f"{{{NS_URI}}}manufacturedProduct"),
    ("partProduct", f"{{{NS_URI}}}partProduct"),  # أجزاء الـ kits
]

ACTIVE_CLASSES = {"ACTIB", "ACTIM", "ACTIR"}

# كود القسم في الـ XML  ->  اسم العمود عندنا
SECTION_MAP = {
    "55106-9": "active_ingredient_text",
    "55105-1": "purpose",
    "34067-9": "uses",
    "34071-1": "warnings",
    "50570-1": "do_not_use",
    "50569-3": "ask_doctor",
    "50568-5": "ask_doctor_pharmacist",
    "50567-7": "when_using",
    "50566-9": "stop_use",
    "53414-9": "pregnancy_breastfeeding",
    "50565-1": "keep_out_of_reach",
    "34068-7": "directions",
    "44425-7": "storage",
    "51727-6": "inactive_ingredients",
    "60561-8": "other_safety",
    "34088-5": "overdosage",
    "53413-1": "questions",
}

# أقسام نتجاهلها (صورة العبوة، بيانات تقنية، تغييرات النسخة)
IGNORE_CODES = {"51945-4", "48780-1", "43683-2"}

# تصنيف بالعنوان (له الأولوية على الكود). الترتيب مهم: أول تطابق يكسب.
TITLE_RULES = [
    (r"principal display panel|package label|package/label|packaging|"
     r"product label|carton|bottle label|\bpdp\b", "ignore"),
    (r"^active ingredient", "active_ingredient_text"),
    (r"^purpose", "purpose"),
    (r"^(uses?|indications?)\b", "uses"),
    (r"^(directions?|dosage)\b", "directions"),
    (r"^do not use", "do_not_use"),
    (r"^ask\b.*(\bpha|\bp\s+harm|pharm)", "ask_doctor_pharmacist"),  # يتحمل الغلطات الإملائية
    (r"^ask\b", "ask_doctor"),
    (r"^when using", "when_using"),
    (r"^stop use", "stop_use"),
    (r"^if (you are )?(pregnant|breast)", "pregnancy_breastfeeding"),
    (r"^keep out of reach", "keep_out_of_reach"),
    (r"^(other information|storage|other$)", "storage"),
    (r"^inactive ingredient", "inactive_ingredients"),
    (r"^overdos(e|age)$", "overdosage"),
    (r"^(questions|comments|call)", "questions"),
    (r"warning|alert|reye|caution", "warnings"),
]

# عنوان عام زي "Warnings" ما يغلبش كود من دول
SPECIFIC_SAFETY = {
    "keep_out_of_reach", "do_not_use", "ask_doctor", "ask_doctor_pharmacist",
    "when_using", "stop_use", "overdosage", "pregnancy_breastfeeding",
    "other_safety",
}

SAFETY_FIELDS = [
    "warnings", "do_not_use", "ask_doctor", "ask_doctor_pharmacist",
    "when_using", "stop_use", "other_safety", "overdosage",
]
SAFETY_RE = re.compile(
    r"do not use|stop use|ask a doctor|warning|allergic reaction|liver|overdose|pregnan",
    re.I,
)

# حروف خفية (BOM وغيره) بتبوّظ مطابقة العناوين
INVISIBLE_RE = re.compile("[\ufeff\u200b\u200c\u200d\u2060\u00ad]")

# ---- جداول الجرعات اللي اتحطت في قسم غلط ----
# لو نص قسم (غير الجرعات) شكله جدول جرعات، نعتبره من قسم الجرعات (directions).
REROUTE_FROM = set(SAFETY_FIELDS) | {
    "pregnancy_breastfeeding", "keep_out_of_reach", "storage",
}
# سطر عنوان جدول: "Age (yr) | Dose (TSP)" أو "Weight (lb) | Age | Dose"
DOSING_HEADER_RE = re.compile(
    r"^(age|weight|body weight|children)\b[^|\n]*\|[^\n]*\b(dose|dosage|dosing)\b",
    re.I | re.M,
)
# جمل مميزة لجداول الجرعات
DOSING_PHRASES_RE = re.compile(
    r"dosage delivery device|^tsp\s*=\s*teaspoon|^tbsp\s*=\s*tablespoon",
    re.I | re.M,
)
# لو النص فيه كلام تحذيرات حقيقي كمان، ما ننقلوش (نعدّه ونراجعه يدوي)
INTERACTION_WORDS_RE = re.compile(
    r"before use if|if you are taking|you are taking|do not use|stop use|"
    r"if pregnant|breast.?feeding|allergic reaction",
    re.I,
)
REROUTED = Counter()   # (القسم الأصلي، العنوان) -> عدد
MIXED = Counter()      # نصوص فيها جدول جرعات + تحذيرات (ما اتنقلتش)


def looks_like_dosing(text):
    return bool(DOSING_HEADER_RE.search(text) or DOSING_PHRASES_RE.search(text))


# ---- أقسام اتصنّفت بالكود الغلط (العنوان فاضي) ----
# بعض النشرات بتحط كذا قسم تحت كود واحد وبدون عنوان، والعناوين بتبقى أول سطر في النص
# ("Stop use and consult a doctor"). نقسم النص عند العناوين دي ونوزّعه على الأقسام الصح.
SPLIT_FROM = {
    "ask_doctor_pharmacist", "ask_doctor", "do_not_use", "when_using", "stop_use",
    "other_safety", "overdosage", "keep_out_of_reach", "pregnancy_breastfeeding",
}
HEADINGS = [
    (re.compile(r"^stop use(?: and| or)?(?: ask| consult)?(?: a)?"
                r"(?: doctor| physician| health(?: care)? professional)?(?: if)?$"), "stop_use"),
    (re.compile(r"^when using(?: this product)?$"), "when_using"),
    (re.compile(r"^do not use$"), "do_not_use"),
    (re.compile(r"^ask a (?:doctor|physician) or pharmacist(?: before use)?"
                r"(?: if(?: you are)?(?: taking)?)?$"), "ask_doctor_pharmacist"),
    (re.compile(r"^ask a (?:doctor|physician)(?: before use)?"
                r"(?: if(?: you (?:have|are))?| when| in)?$"), "ask_doctor"),
    (re.compile(r"^keep out of reach of children$"), "keep_out_of_reach"),
]
PREG_LINE_RE = re.compile(r"^[•■♦\-\s]*if (?:you are )?(?:pregnant|breast)", re.I)
# سطر الحمل ينتقل لقسم الحمل بس لو الجملة كاملة وفيها الإجراء (اسأل/استشر...).
# السطر اللي هو "شرط" بس (if pregnant or lactating) بيفضل مع القسم اللي تحت عنوانه
# (مثلاً تحت "Do not use")، لأن معناه بيعتمد على العنوان.
ACTION_RE = re.compile(r"\b(?:ask|consult|contact|seek|talk|speak)\b", re.I)
SPLIT_STATS = Counter()   # (القسم الأصلي، القسم الجديد) -> عدد الأسطر

# ---- بنود "Stop use" اللي جت من غير عنوانها ----
# بعض النشرات (Lidocaine patch مثلاً) بتحط بنود زي "Condition worsens" /
# "Symptoms persist for more than 7 days" تحت كود "اسأل الدكتور" من غير سطر العنوان.
# لو كل أسطر القطعة بنود من النوع ده، نعتبرها stop_use.
STOP_ITEM_RE = re.compile(
    r"^[•■♦\-\s]*(?:"
    r"(?:your\s+)?(?:condition|conditions|symptoms?|pain|redness|irritation|rash|swelling)\b"
    r"[^.]*\b(?:worsens?|persists?|lasts?|clears? up|returns?|gets? worse|increases?|develops?|occurs?)\b"
    r"|(?:localized\s+)?skin reactions?\b[^.]*\boccur"
    r")", re.I)
STOP_FROM = {"ask_doctor_pharmacist", "ask_doctor"}
STOP_REROUTED = Counter()


def all_stop_items(text):
    lines = [l for l in text.split("\n") if l.strip()]
    return bool(lines) and all(STOP_ITEM_RE.match(l) for l in lines)


def heading_category(line):
    t = INVISIBLE_RE.sub("", line)
    t = " ".join(t.strip("•■♦-– ").lower().split()).rstrip(":. ")
    if not t or len(t) > 60:
        return None
    for rx, cat in HEADINGS:
        if rx.match(t):
            return cat
    return None


def split_by_headings(name, text):
    """يرجّع [(اسم القسم، النص)]. بيقسم بس لو فيه عنوان قسم تاني جوه النص."""
    buckets, order, current = {}, [], name

    def put(cat, line):
        if cat not in buckets:
            buckets[cat] = []
            order.append(cat)
        buckets[cat].append(line)

    for line in text.split("\n"):
        cat = heading_category(line)
        if cat:
            current = cat                      # سطر العنوان نفسه مش بنحطه في النص
            continue
        if PREG_LINE_RE.match(line) and ACTION_RE.search(line):
            put("pregnancy_breastfeeding", line)
            if current != "pregnancy_breastfeeding":
                SPLIT_STATS[(name, "pregnancy_breastfeeding")] += 1
            continue
        put(current, line)
        if current != name:
            SPLIT_STATS[(name, current)] += 1
    return [(c, "\n".join(buckets[c])) for c in order if buckets[c]]


BLOCK_TAGS = {"paragraph", "item", "list", "tr", "caption", "br", "title"}
BULLETS = {"•", "·", "▪", "◦", "○"}


def local(tag):
    return tag.split("}")[-1] if isinstance(tag, str) else ""


def cell_text(cell):
    return " ".join(t.strip() for t in cell.itertext() if t and t.strip())


def element_text(el):
    """يطلّع النص من عنصر XML مع الحفاظ على الفقرات والقوائم.
    صفوف الجداول بتتحول لسطر واحد: خلية | خلية | خلية."""
    parts = []

    def walk(e):
        tag = local(e.tag)
        if tag == "tr":
            cells = [cell_text(c) for c in e if local(c.tag) in {"td", "th"}]
            if any(cells):
                parts.append(" | ".join(cells))
            parts.append("\n")
            return
        if e.text:
            parts.append(e.text)
        for child in e:
            walk(child)
            if child.tail:
                parts.append(child.tail)
        if tag in BLOCK_TAGS:
            parts.append("\n")
        elif tag in {"td", "th"}:
            parts.append(" ")

    walk(el)
    return "".join(parts)


def clean_text(s):
    s = INVISIBLE_RE.sub("", s.replace("\xa0", " "))
    lines = [" ".join(line.split()) for line in s.split("\n")]
    lines = [line for line in lines if line]

    out, pending = [], ""
    for line in lines:
        if line in BULLETS:
            pending = "• "  # نلزق العلامة بالسطر اللي بعدها
            continue
        out.append(pending + line)
        pending = ""
    return "\n".join(out)


def norm_title(title):
    t = title.lower().replace("’", "'")
    t = re.sub(r"\s+", " ", t)
    return t.strip(" :.*-–—")


def classify_title(title):
    """يرجّع اسم العمود حسب العنوان، أو 'ignore'، أو None لو العنوان مش معروف."""
    t = norm_title(title)
    if not t:
        return None
    for pattern, field in TITLE_RULES:
        if re.search(pattern, t):
            return field
    return None


def find_attr(root, xpath, attr):
    el = root.find(xpath, NS)
    return el.get(attr) if el is not None else None


def strength(ing):
    num = ing.find("h:quantity/h:numerator", NS)
    den = ing.find("h:quantity/h:denominator", NS)
    if num is None:
        return ""
    s = f"{num.get('value', '')} {num.get('unit', '')}".strip()
    if den is not None and den.get("unit") not in (None, "1"):
        s += " per " + f"{den.get('value', '')} {den.get('unit', '')}".strip()
    return s


def parse_label(path):
    root = ET.parse(path).getroot()
    rec = {
        "setid": find_attr(root, "h:setId", "root"),
        "version": find_attr(root, "h:versionNumber", "value"),
        "effective_time": find_attr(root, "h:effectiveTime", "value"),
        "doc_type": find_attr(root, "h:code", "code"),
    }

    title_el = root.find("h:title", NS)
    rec["title"] = clean_text(element_text(title_el)) if title_el is not None else ""

    org = root.find(
        "h:author/h:assignedEntity/h:representedOrganization/h:name", NS
    )
    rec["labeler"] = clean_text(element_text(org)) if org is not None else ""

    # المنتجات والمواد الفعالة (بما فيها أجزاء الـ kits)
    products = []
    for kind, tag in PRODUCT_TAGS:
        for mp in root.iter(tag):
            name_el = mp.find("h:name", NS)
            if name_el is None:
                continue
            form = mp.find("h:formCode", NS)
            actives = []
            for ing in mp.findall("h:ingredient", NS):
                if ing.get("classCode") not in ACTIVE_CLASSES:
                    continue
                sub = ing.find("h:ingredientSubstance/h:name", NS)
                actives.append({
                    "name": clean_text(element_text(sub)) if sub is not None else "",
                    "strength": strength(ing),
                })
            products.append({
                "name": clean_text(element_text(name_el)),
                "form": form.get("displayName") if form is not None else "",
                "kit_part": kind == "partProduct",
                "actives": actives,
            })
    rec["products"] = products
    rec["is_kit"] = any(p["kit_part"] for p in products)
    rec["active_ingredients"] = sorted(
        {a["name"] for p in products for a in p["actives"] if a["name"]}
    )

    # الأقسام النصية: العنوان أولاً، وبعدها الكود
    sections = {name: [] for name in set(SECTION_MAP.values())}
    unclassified = []
    other_codes = Counter()
    conflicts = Counter()

    for sec in root.iter(SECTION_TAG):
        code_el = sec.find("h:code", NS)
        code = code_el.get("code") if code_el is not None else None
        code_name = SECTION_MAP.get(code)

        t_el = sec.find("h:title", NS)
        title = clean_text(element_text(t_el)).replace("\n", " ") if t_el is not None else ""
        title_name = classify_title(title)

        if title_name == "ignore":
            continue

        text_el = sec.find("h:text", NS)
        text = clean_text(element_text(text_el)) if text_el is not None else ""

        name = title_name or code_name
        if title_name and code_name and title_name != code_name:
            conflicts[(code_name, title_name)] += 1
            # عنوان عام زي "Warnings" ما يغلبش كود أدق
            if title_name == "warnings" and code_name in SPECIFIC_SAFETY:
                name = code_name

        if name is None:
            if code in IGNORE_CODES:
                continue
            other_codes[(code, code_el.get("displayName") if code_el is not None else "")] += 1
            if len(text) >= 10 and text.lower() != "drug facts":
                unclassified.append({"title": title, "text": text})
            continue

        # بعض العناوين جزء من الجملة نفسها ("Keep out of reach of children." / "If pregnant or breast-feeding,")
        if (name in {"keep_out_of_reach", "pregnancy_breastfeeding"}
                and title and classify_title(title) == name):
            t = title.strip()
            if not text:
                text = t
            elif t.lower().rstrip(":., ") not in text.lower():
                text = f"{t} {text}"

        if not text:
            continue

        # قسم فيه عناوين أقسام تانية جواه (حتى لو له عنوان) -> نقسمه
        if name in SPLIT_FROM:
            pieces = split_by_headings(name, text)
        else:
            pieces = [(name, text)]

        for pname, ptext in pieces:
            # بنود Stop use من غير عنوان -> stop_use
            if pname in STOP_FROM and all_stop_items(ptext):
                STOP_REROUTED[pname] += 1
                pname = "stop_use"

            # جدول جرعات اتحط في قسم غير الجرعات -> نرجّعه لقسم directions
            if pname in REROUTE_FROM and looks_like_dosing(ptext):
                key = (pname, (title[:40] or str(code)))
                if INTERACTION_WORDS_RE.search(ptext):
                    MIXED[key] += 1
                else:
                    REROUTED[key] += 1
                    pname = "directions"

            # عناوين التحذيرات الفرعية (Liver warning, Allergy alert) نحتفظ بيها
            if pname == "warnings" and title and norm_title(title) not in {"warning", "warnings"}:
                ptext = f"{title.rstrip(':')}: {ptext}"
            if ptext not in sections[pname]:
                sections[pname].append(ptext)

    for name, texts in sections.items():
        rec[name] = "\n\n".join(texts)
    rec["unclassified"] = unclassified

    # علامات الجودة
    rec["has_active"] = bool(rec["active_ingredients"] or rec["active_ingredient_text"])
    rec["has_uses"] = bool(rec["uses"])
    rec["has_directions"] = bool(rec["directions"])
    rec["has_safety"] = any(rec[k] for k in SAFETY_FIELDS)

    return rec, other_codes, conflicts


def main():
    files = sorted(XML_DIR.glob("*.xml"))
    out_path = OUT_DIR / "labels_parsed.jsonl"
    errors = []
    other_total, conflicts_total = Counter(), Counter()
    present = Counter()
    no_safety_titles = Counter()
    recoverable = 0
    parsed = 0

    with open(out_path, "w", encoding="utf-8") as f:
        for path in tqdm(files):
            try:
                rec, other, conflicts = parse_label(path)
            except Exception as e:
                errors.append({"file": path.name, "error": repr(e)})
                continue
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            parsed += 1
            other_total.update(other)
            conflicts_total.update(conflicts)

            for key in ["purpose", "uses", "warnings", "directions",
                        "has_active", "has_uses", "has_directions",
                        "has_safety", "is_kit"]:
                if rec[key]:
                    present[key] += 1

            if not rec["has_safety"]:
                for u in rec["unclassified"]:
                    no_safety_titles[(u["title"].lower()[:40]) or "(no title)"] += 1
                if any(SAFETY_RE.search(u["title"] + " " + u["text"])
                       for u in rec["unclassified"]):
                    recoverable += 1

    if errors:
        with open(OUT_DIR / "parse_errors.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["file", "error"])
            w.writeheader()
            w.writerows(errors)

    print("\n===== Parse report =====")
    print("Files:", len(files), "| parsed:", parsed, "| errors:", len(errors))
    for e in errors[:5]:
        print("  ERROR:", e["file"], "|", e["error"][:150])

    print("\nCoverage (labels that have the field):")
    for key, count in present.items():
        print(f"  {key}: {count} ({count / max(parsed, 1):.1%})")

    print("\nTitle-vs-code conflicts (code field -> title field):")
    for (code_name, title_name), count in conflicts_total.most_common(10):
        print(f"  {code_name} -> {title_name}: {count}")

    print("\nLabels with NO safety text:", parsed - present["has_safety"])
    print("  of them, with safety-like text stuck in unclassified sections:", recoverable)
    print("  top unclassified titles inside those labels:")
    for title, count in no_safety_titles.most_common(12):
        print(f"    {count:4d}  {title}")

    print("\nTop section codes still unmapped:")
    for (code, name), count in other_total.most_common(10):
        print(f"  {code} | {name} | {count}")

    print("\nDosing tables moved back to 'directions':", sum(REROUTED.values()))
    for (name, title), count in REROUTED.most_common(10):
        print(f"  {count:5d}  from {name} | title: {title!r}")
    print("Dosing tables mixed with warning text (NOT moved, review):", sum(MIXED.values()))
    for (name, title), count in MIXED.most_common(10):
        print(f"  {count:5d}  in {name} | title: {title!r}")

    print("\nStop-use items (no heading) moved to stop_use:", sum(STOP_REROUTED.values()))
    for name, count in STOP_REROUTED.most_common():
        print(f"  {count:5d}  from {name}")

    print("\nLines moved to the right section:", sum(SPLIT_STATS.values()))
    for (src, dst), count in SPLIT_STATS.most_common(12):
        print(f"  {count:5d}  {src} -> {dst}")


if __name__ == "__main__":
    main()