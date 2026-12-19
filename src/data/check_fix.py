import json

from parse_labels import OUT_DIR

TARGETS = {
    "c0769941-bcf2-4237-b70c-a79089ad5335": "Naproxen PM",
    "eac771e2-4c1a-3808-e053-2995a90ac5fc": "Peace Out Acne",
}

with open(OUT_DIR / "labels_parsed.jsonl", encoding="utf-8") as f:
    for line in f:
        rec = json.loads(line)
        name = TARGETS.get(rec["setid"])
        if not name:
            continue
        print("=" * 60)
        print(name)
        print("keep_out_of_reach:", rec["keep_out_of_reach"])
        print("pregnancy_breastfeeding:", rec["pregnancy_breastfeeding"][:160])
        print("storage:", rec["storage"][:120])