import json
import random
import xml.etree.ElementTree as ET
from collections import defaultdict

from parse_labels import (
    NS, OUT_DIR, SECTION_MAP, SECTION_TAG, XML_DIR,
    classify_title, clean_text, element_text,
)

# ---------- 1) الملفين اللي فشلوا ----------
print("=" * 80)
print("PART 1: failed files")
for name in ["2dbd56d5-2bb5-4697-b7cb-e4c154321997.xml",
             "31257238-a0b0-4f2c-98ea-c24b8a6dc30a.xml"]:
    data = (XML_DIR / name).read_bytes()
    print(f"\n{name} | size = {len(data)} bytes")
    print(data[:200])

# ---------- 2) أمثلة من التعارضات (العنوان vs الكود) ----------
print("\n" + "=" * 80)
print("PART 2: title-vs-code conflicts (3 examples each)")
random.seed(7)
files = sorted(XML_DIR.glob("*.xml"))
sample = random.sample(files, 1500)

examples = defaultdict(list)
counts = defaultdict(int)
for path in sample:
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError:
        continue
    for sec in root.iter(SECTION_TAG):
        code_el = sec.find("h:code", NS)
        code_name = SECTION_MAP.get(code_el.get("code")) if code_el is not None else None
        t_el = sec.find("h:title", NS)
        title = clean_text(element_text(t_el)).replace("\n", " ") if t_el is not None else ""
        title_name = classify_title(title)
        if not (title_name and title_name != "ignore" and code_name
                and title_name != code_name):
            continue
        text_el = sec.find("h:text", NS)
        text = clean_text(element_text(text_el)).replace("\n", " ") if text_el is not None else ""
        key = (code_name, title_name)
        counts[key] += 1
        if len(examples[key]) < 3:
            examples[key].append((title[:50], text[:110]))

for key, n in sorted(counts.items(), key=lambda x: -x[1])[:8]:
    print(f"\n### code says '{key[0]}'  ->  title says '{key[1]}'   ({n} in sample)")
    for title, text in examples[key]:
        print(f"   title: {title!r}")
        print(f"   text : {text!r}")

# ---------- 3) 3 labels عشوائية للمقارنة اليدوية ----------
print("\n" + "=" * 80)
print("PART 3: random labels to compare with DailyMed website")
rows = [json.loads(line) for line in open(OUT_DIR / "labels_parsed.jsonl", encoding="utf-8")]
random.seed(11)
for rec in random.sample(rows, 3):
    print("\n" + "-" * 80)
    print("setid :", rec["setid"])
    print("link  : https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid=" + rec["setid"])
    print("title :", rec["title"][:90])
    for p in rec["products"][:2]:
        print("product:", p["name"], "|", p["form"], "|", p["actives"])
    for key in ["purpose", "uses", "directions", "do_not_use", "stop_use"]:
        print(f"{key:11}:", rec[key][:150].replace("\n", " / "))