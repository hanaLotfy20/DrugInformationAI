import json
import time
from pathlib import Path

import numpy as np
import torch
from sentence_transformers import SentenceTransformer

from retriever import kb_fingerprint

ROOT = Path(__file__).resolve().parents[2]
KB = ROOT / "data" / "processed" / "kb_chunks.jsonl"
IDX = ROOT / "data" / "index"
IDX.mkdir(parents=True, exist_ok=True)

chunks = []
with open(KB, encoding="utf-8") as f:
    for line in f:
        chunks.append(json.loads(line))
print("Chunks:", len(chunks))

device = "cuda" if torch.cuda.is_available() else "cpu"
model = SentenceTransformer("BAAI/bge-m3", device=device)
if device == "cuda":
    model.half()
model.max_seq_length = 512

texts = [c["text"] for c in chunks]

lens = [len(ids) for ids in model.tokenizer(texts, add_special_tokens=True)["input_ids"]]
print("Token length: avg %d | max %d | over 512: %d" % (
    sum(lens) / len(lens), max(lens), sum(l > 512 for l in lens)))

t0 = time.time()
emb = model.encode(
    texts, batch_size=32, normalize_embeddings=True,
    show_progress_bar=True, convert_to_numpy=True,
)
print(f"Encoded {len(texts)} chunks in {time.time() - t0:.0f}s | shape {emb.shape}")

np.save(IDX / "embeddings.npy", emb.astype(np.float16))
(IDX / "index_info.json").write_text(
    json.dumps({
        "model": "BAAI/bge-m3",
        "count": len(chunks),
        "dim": int(emb.shape[1]),
        "fingerprint": kb_fingerprint(chunks),
    }),
    encoding="utf-8",
)
print("Saved to data/index/ (embeddings.npy + index_info.json)")