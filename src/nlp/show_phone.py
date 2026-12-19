import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import phrase_lib as pl  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
path = ROOT / "data" / "processed" / "kb_chunks.jsonl"
N = int(sys.argv[1]) if len(sys.argv) > 1 else 8

seen, shown = set(), 0
with open(path, encoding="utf-8") as f:
    for line in f:
        c = json.loads(line)
        typ = c.get("chunk_type") or c.get("type")
        if typ not in ("keep_out_of_reach", "overdosage"):
            continue
        body = c["text"].split("\n", 1)[-1]
        lines = pl.merge_wrapped(pl.raw_lines(body))
        for ln in lines:
            key = pl.make_key(pl.clean_basic(ln))[0]
            if "{3}" in key and ln not in seen:
                seen.add(ln)
                print(repr(ln[:200]))
                shown += 1
                if shown >= N:
                    sys.exit()
print("shown:", shown)