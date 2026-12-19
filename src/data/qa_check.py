import json
import random
import xml.etree.ElementTree as ET

from parse_labels import (
    NS, OUT_DIR, SECTION_MAP, SECTION_TAG, XML_DIR,
    classify_title, clean_text, element_text,
)

LINK = "https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid="
lines = []


def out(s=""):
    lines.append(s)


rows = {}
with open(OUT_DIR / "labels_parsed.jsonl", encoding="utf-8") as f:
    for line in f:
        rec = json.loads(line)
        rows[rec["setid"]] = rec

FIELDS = [
    "active_ingredient_text", "purpose", "uses", "directions",
    "do_not_use", "ask_doctor", "ask_doctor_pharmacist", "when_using",
    "stop_use", "warnings", "other_safety", "keep_out_of_reach",
]

# ---------- PART 1 ----------
out("PART 1: full parsed records (compare with the DailyMed website)")
for setid in ["c0769941-bcf2-4237-b70c-a79089ad5335",
              "eac771e2-4c1a-3808-e053-2995a90ac5fc"]:
    rec = rows[setid]
    out("=" * 80)
    out(rec["title"].replace("\n", " ")[:90])
    out(LINK + setid)
    for p in rec["products"]:
        actives = "; ".join(f"{a['name']} {a['strength']}" for a in p["actives"])
        out(f"PRODUCT: {p['name']} | {p['form']} | {actives}")
    for k in FIELDS:
        out(f"\n[{k}]")
        out(rec[k] or "(empty)")

# ---------- PART 2 ----------
out("\n" + "=" * 80)
out("PART 2: remaining conflicts: code=ask_doctor_pharmacist but title=ask_doctor")
found = []
for path in sorted(XML_DIR.glob("*.xml")):
    root = ET.parse(path).getroot()
    for sec in root.iter(SECTION_TAG):
        code_el = sec.find("h:code", NS)
        if code_el is None or SECTION_MAP.get(code_el.get("code")) != "ask_doctor_pharmacist":
            continue
        t_el = sec.find("h:title", NS)
        title = clean_text(element_text(t_el)).replace("\n", " ") if t_el is not None else ""
        if classify_title(title) != "ask_doctor":
            continue
        text_el = sec.find("h:text", NS)
        text = clean_text(element_text(text_el)).replace("\n", " ") if text_el is not None else ""
        found.append((title[:70], text[:120]))
out(f"total: {len(found)}")
random.seed(3)
for title, text in random.sample(found, min(8, len(found))):
    out(f"  title: {title!r}")
    out(f"  text : {text!r}")

# ---------- PART 3 ----------
no_safety = [r for r in rows.values() if not r["has_safety"]]
out("\n" + "=" * 80)
out(f"PART 3: labels with no safety text: {len(no_safety)} (6 random, check on website)")
random.seed(5)
for rec in random.sample(no_safety, 6):
    out(f"  {rec['title'].replace(chr(10), ' ')[:60]!r} | {rec['active_ingredients']}")
    out(f"    {LINK}{rec['setid']}")

report = "\n".join(lines)
(OUT_DIR / "qa_report.txt").write_text(report, encoding="utf-8")
print(report)
print("\nSaved to data/processed/qa_report.txt")