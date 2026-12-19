import json
from pathlib import Path

import numpy as np

SRC = Path(__file__).resolve().parent
ROOT = SRC.parent

# الملف : كلمات لازم تكون جواه (لو مش موجودة يبقى النسخة قديمة)
EXPECTED = {
    "data/parse_labels.py": ['" per " + f'],
    "data/dedupe_labels.py": ["def content_key"],
    "data/drug_scope.py": ["dialysis"],
    "data/assign_scope.py": ["OUT_OF_SCOPE_PURPOSE"],
    "data/build_cards.py": ["def make_card"],
    "data/build_kb.py": ["skipped_uses"],
    "data/check_fix.py": ["Naproxen PM"],
    "data/audit_kb.py": ["DIRECTION_LIKE"],
    "data/run_pipeline.py": ["rag/build_index.py"],
    "nlp/text_utils.py": ["def arabic_variants"],
    "nlp/names_ar.py": ["AUTO_BRAND_ALLOWLIST"],
    "nlp/coverage.py": ["PRODUCT_NOTES"],
    "nlp/entities.py": ["self.notes"],
    "nlp/intents.py": ["INTENT_TYPES"],
    "nlp/symptoms.py": ["contained"],
    "nlp/build_brand_index.py": ["AUTO"] if False else ["brand_index.json"],
    "rag/retriever.py": ["kb_fingerprint"],
    "rag/build_index.py": ["kb_fingerprint"],
    "rag/pipeline.py": ["combo_products", "is_child_chunk"],
    "rag/test_pipeline.py": ["COMBO"],
}

all_py = [p for p in SRC.rglob("*.py")]
problems = 0
print("=" * 78)
for rel, markers in EXPECTED.items():
    path = SRC / rel
    if not path.exists():
        status = "MISSING"
        problems += 1
    else:
        text = path.read_text(encoding="utf-8", errors="replace")
        absent = [m for m in markers if m not in text]
        if absent:
            status = "OUTDATED (old version)"
            problems += 1
        else:
            status = "OK"
    print(f"{status:24} {rel}")
    for other in all_py:
        if other.name == path.name and other.resolve() != path.resolve():
            print(f"{'':24}   !! duplicate in wrong folder: {other.relative_to(SRC)}")
            problems += 1

print("=" * 78)
kb = ROOT / "data" / "processed" / "kb_chunks.jsonl"
emb = ROOT / "data" / "index" / "embeddings.npy"
info = ROOT / "data" / "index" / "index_info.json"
n_chunks = sum(1 for _ in open(kb, encoding="utf-8")) if kb.exists() else None
n_emb = np.load(emb, mmap_mode="r").shape[0] if emb.exists() else None
has_fp = info.exists() and "fingerprint" in info.read_text(encoding="utf-8")
print(f"INDEX: chunks={n_chunks} | embeddings={n_emb} | fingerprint saved={has_fp}")
if n_chunks != n_emb or not has_fp:
    print("INDEX STATUS: STALE -> run: python src\\rag\\build_index.py")
    problems += 1
else:
    print("INDEX STATUS: OK (still needs the fingerprint to match: retriever will check)")
print("=" * 78)
print("PROBLEMS FOUND:", problems)