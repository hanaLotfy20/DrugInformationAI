import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
TOKEN = re.compile(r"[a-z0-9]+")


def kb_fingerprint(chunks):
    """بصمة لقاعدة المعرفة: لو اتغيّرت، الفهرس القديم ما ينفعش."""
    h = hashlib.sha1()
    for c in chunks:
        h.update((c["chunk_id"] + "|" + c["text"] + "\n").encode("utf-8"))
    return h.hexdigest()


def body_of(chunk):
    return chunk["text"].split("\n", 1)[-1]


def body_key(chunk):
    return " ".join(sorted(set(TOKEN.findall(body_of(chunk).lower()))))


class Retriever:
    def __init__(self, device="cpu"):
        self.device = device
        self.chunks = []
        with open(ROOT / "data" / "processed" / "kb_chunks.jsonl", encoding="utf-8") as f:
            for line in f:
                self.chunks.append(json.loads(line))

        info_path = ROOT / "data" / "index" / "index_info.json"
        info = json.loads(info_path.read_text(encoding="utf-8")) if info_path.exists() else {}
        if info.get("fingerprint") != kb_fingerprint(self.chunks):
            raise RuntimeError(
                "الفهرس قديم أو مش متطابق مع قاعدة المعرفة. شغّلي: python src\\rag\\build_index.py"
            )

        self.emb = np.load(ROOT / "data" / "index" / "embeddings.npy").astype(np.float32)
        assert len(self.chunks) == len(self.emb), "الفهرس مش متطابق: أعيدي build_index.py"
        self.nlab = np.array([max(c["n_labels"], 1) for c in self.chunks], dtype=np.float32)
        self.by_set = defaultdict(list)
        for i, c in enumerate(self.chunks):
            self.by_set[frozenset(c["ingredients"])].append(i)
        self._model = None

    @property
    def model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer("BAAI/bge-m3", device=self.device)
            self._model.max_seq_length = 512
        return self._model

    def encode(self, text):
        return self.model.encode([text], normalize_embeddings=True)[0]

    def candidates_for(self, ingredients):
        """نفس مجموعة المواد بالظبط أولاً، وبعدين أي مجموعة تحتويها."""
        key = frozenset(ingredients)
        exact = self.by_set.get(key)
        if exact:
            return list(exact), "exact"
        found = [i for k, idxs in self.by_set.items() if key <= k for i in idxs]
        return found, ("contains" if found else "none")

    def rank(self, idxs, qvec, types, top=2):
        pool = [i for i in idxs if self.chunks[i]["type"] in types]
        reliable = [i for i in pool if self.chunks[i]["reliable"]]
        pool = reliable or pool
        if not pool:
            return []
        sims = self.emb[pool] @ qvec
        score = sims + 0.01 * np.log10(self.nlab[pool])
        out, seen = [], set()
        for j in np.argsort(-score):
            c = self.chunks[pool[j]]
            key = (c["type"], body_key(c))
            if key in seen:
                continue
            seen.add(key)
            out.append({"score": float(sims[j]), "chunk": c})
            if len(out) >= top:
                break
        return out

    def global_search(self, qvec, top=5):
        sims = self.emb @ qvec
        out, seen = [], set()
        for i in np.argsort(-sims)[:300]:
            c = self.chunks[i]
            key = (c["type"], body_key(c))
            if key in seen:
                continue
            seen.add(key)
            out.append({"score": float(sims[i]), "chunk": c})
            if len(out) >= top:
                break
        return out