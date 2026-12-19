import json
import time
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

ROOT = Path(__file__).resolve().parents[2]
chunks = []
with open(ROOT / "data" / "processed" / "kb_chunks.jsonl", encoding="utf-8") as f:
    for line in f:
        chunks.append(json.loads(line))
emb = np.load(ROOT / "data" / "index" / "embeddings.npy").astype(np.float32)
assert len(chunks) == len(emb), "الفهرس مش متطابق مع الـ chunks: أعيدي بناءه"

# الاستعلام على CPU عشان نسيب الكارت للـ LLM والصوت
model = SentenceTransformer("BAAI/bge-m3", device="cpu")
model.max_seq_length = 512

QUERIES = [
    "what is acetaminophen used for?",
    "can I take ibuprofen if I have stomach ulcers?",
    "adult dose of loratadine",
    "is diphenhydramine safe during pregnancy?",
    "medicine for heartburn",
    "ايه استخدامات الباراسيتامول؟",
    "الايبوبروفين ينفع مع قرحة المعدة؟",
    "دواء للحساسية والعطس",
    "جرعة الكلاريتين للكبار",
    "بنادول بيتاخد لإيه؟",
    "علاج الاسهال",
    "ينفع اخد بروفين مع اسبرين؟",
]

for q in QUERIES:
    t0 = time.time()
    qv = model.encode([q], normalize_embeddings=True)[0]
    sims = emb @ qv
    top = np.argsort(-sims)[:5]
    ms = (time.time() - t0) * 1000
    print("\n" + "=" * 90)
    print(f"Q: {q}   ({ms:.0f} ms)")
    for i in top:
        c = chunks[i]
        body = c["text"].split("\n", 1)[1][:70].replace("\n", " ")
        print(f"  {sims[i]:.3f} | {c['type']:22} | {' + '.join(c['ingredients'])[:28]:28} | {body}")