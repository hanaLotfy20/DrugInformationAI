from collections import Counter

import pandas as pd
import xml.etree.ElementTree as ET

from parse_labels import (
    NS, OUT_DIR, SECTION_MAP, SECTION_TAG, XML_DIR, clean_text, element_text,
)

df = pd.read_json(
    OUT_DIR / "labels_parsed.jsonl", lines=True,
    convert_dates=False, dtype={"setid": str},
)

SAFETY_COLS = [
    "warnings", "do_not_use", "ask_doctor", "ask_doctor_pharmacist",
    "when_using", "stop_use", "other_safety",
]
has_safety = (df[SAFETY_COLS] != "").any(axis=1)

checks = {
    "no uses": df["uses"] == "",
    "no directions": df["directions"] == "",
    "no warnings section": df["warnings"] == "",
    "no safety text at all": ~has_safety,
    "no structured active ingredient": df["active_ingredients"].apply(len) == 0,
}


def unmapped_titles(setid):
    root = ET.parse(XML_DIR / f"{setid}.xml").getroot()
    titles = []
    for sec in root.iter(SECTION_TAG):
        code_el = sec.find("h:code", NS)
        if code_el is None or code_el.get("code") in SECTION_MAP:
            continue
        t = sec.find("h:title", NS)
        titles.append(clean_text(element_text(t)).lower()[:50] if t is not None else "(no title)")
    return titles


print("Total labels:", len(df))
for name, mask in checks.items():
    group = df[mask]
    print(f"\n===== {name}: {len(group)} ({len(group) / len(df):.1%}) =====")
    for _, row in group.head(4).iterrows():
        print("  ", row["setid"], "|", row["title"][:70])
    counter = Counter()
    for setid in group["setid"].head(300):
        counter.update(unmapped_titles(setid))
    print("  Unmapped section titles in this group:")
    for title, count in counter.most_common(12):
        print(f"    {count:4d}  {title}")