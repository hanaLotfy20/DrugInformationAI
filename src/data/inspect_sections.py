from collections import Counter
import xml.etree.ElementTree as ET

from parse_labels import (
    NS, NS_URI, XML_DIR, clean_text, element_text, local,
)

# عينة من الـ labels الناقصة اللي ظهرت في الفحص
SETIDS = [
    "008a5dc6-136b-4809-bec6-0a7ecf1f3981",  # Drug Facts - no uses
    "0249c123-f4a2-4593-b81c-7295175ad6cb",  # Hydrocortisone Cream - no uses/directions
    "0038bc38-c205-4d8d-ab78-1abbcd76829e",  # CVS Allergy Relief - no warnings
    "0050b639-5fb6-4503-ae73-e319cf037027",  # Drug Facts - no safety text
    "00ef5b30-71d0-4cb4-84a3-48c67d1cea2a",  # Aleve - no safety text
    "0028f88d-a9fe-4cfa-a6c6-168f9689b5f6",  # Toothpaste - no warnings
]
KIT_SETID = "0175332e-9cd9-491b-b6b9-a72ff33f4e7d"  # Amazon Basics - no active ingredient


def dump(sec, depth=0):
    code_el = sec.find("h:code", NS)
    code = code_el.get("code") if code_el is not None else "-"
    t = sec.find("h:title", NS)
    title = clean_text(element_text(t)).replace("\n", " ")[:40] if t is not None else "(no title)"
    text_el = sec.find("h:text", NS)
    text = clean_text(element_text(text_el)).replace("\n", " ") if text_el is not None else ""
    print(f"{'  ' * depth}[{code}] {title} | chars={len(text)} | {text[:70]!r}")
    for comp in sec.findall("h:component", NS):
        for child in comp.findall("h:section", NS):
            dump(child, depth + 1)


def dump_label(setid):
    root = ET.parse(XML_DIR / f"{setid}.xml").getroot()
    print("\n" + "=" * 90)
    print(setid)
    body = root.find("h:component/h:structuredBody", NS)
    for comp in body.findall("h:component", NS):
        for sec in comp.findall("h:section", NS):
            dump(sec)


def ingredient_paths(setid):
    root = ET.parse(XML_DIR / f"{setid}.xml").getroot()
    parent = {child: p for p in root.iter() for child in p}
    seen = Counter()
    for ing in root.iter(f"{{{NS_URI}}}ingredient"):
        chain, node = [], parent.get(ing)
        while node is not None and len(chain) < 6:
            chain.append(local(node.tag))
            node = parent.get(node)
        seen[(ing.get("classCode"), " < ".join(chain))] += 1
    print("\n" + "=" * 90)
    print("INGREDIENT LOCATIONS for", setid)
    for (cls, chain), count in seen.most_common(8):
        print(f"{count:3d} x classCode={cls} | inside: {chain}")


for s in SETIDS:
    dump_label(s)
ingredient_paths(KIT_SETID)