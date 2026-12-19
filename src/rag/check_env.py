import time

import torch

print("torch:", torch.__version__)
print("CUDA available:", torch.cuda.is_available())
if torch.cuda.is_available():
    print("GPU:", torch.cuda.get_device_name(0))
    print("VRAM total (GB):", round(torch.cuda.get_device_properties(0).total_memory / 1e9, 1))

from sentence_transformers import SentenceTransformer

device = "cuda" if torch.cuda.is_available() else "cpu"
t0 = time.time()
model = SentenceTransformer("BAAI/bge-m3", device=device)
if device == "cuda":
    model.half()
model.max_seq_length = 512
print(f"Model loaded on {device} in {time.time() - t0:.0f}s")

passages = [
    "Acetaminophen: temporarily relieves minor aches and pains due to headache, toothache, backache, and temporarily reduces fever.",
    "Loratadine: temporarily relieves symptoms due to hay fever such as sneezing, runny nose, itchy watery eyes.",
    "Calcium carbonate: relieves heartburn, acid indigestion and upset stomach.",
]
names = ["acetaminophen", "loratadine", "calcium carbonate"]
queries = [
    "what is paracetamol used for?",
    "بنادول بيتاخد لإيه؟",
    "دواء للحساسية والعطس",
    "علاج حموضة المعدة",
]

p_emb = model.encode(passages, normalize_embeddings=True, convert_to_tensor=True)
q_emb = model.encode(queries, normalize_embeddings=True, convert_to_tensor=True)
sims = (q_emb @ p_emb.T).float().cpu().numpy()

print()
for q, row in zip(queries, sims):
    best = row.argmax()
    print(f"{q:32} -> {names[best]:18} scores: " + ", ".join(f"{s:.2f}" for s in row))

if device == "cuda":
    print("\nPeak VRAM used (GB):", round(torch.cuda.max_memory_allocated() / 1e9, 2))

batch = passages * 100
t0 = time.time()
model.encode(batch, batch_size=32, normalize_embeddings=True)
print(f"300 passages encoded in {time.time() - t0:.1f}s")