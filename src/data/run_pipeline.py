import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent
LOG = SRC.parent / "data" / "processed" / "pipeline_log.txt"
STEPS = [
    "data/parse_labels.py", "data/dedupe_labels.py", "data/assign_scope.py",
    "data/build_cards.py", "data/build_kb.py", "data/check_fix.py",
    "rag/build_index.py",
]

env = {**os.environ, "PYTHONIOENCODING": "utf-8", "TQDM_DISABLE": "1"}

with open(LOG, "w", encoding="utf-8") as log:
    for step in STEPS:
        header = f"\n{'#' * 70}\nRUNNING {step}\n"
        print(header)
        log.write(header)
        proc = subprocess.Popen(
            [sys.executable, str(SRC / step)],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", env=env,
        )
        for line in proc.stdout:
            print(line, end="")
            log.write(line)
        proc.wait()
        if proc.returncode != 0:
            msg = f"\nSTOPPED: error in {step}\n"
            print(msg)
            log.write(msg)
            break

print("\nDone. Full log saved in data/processed/pipeline_log.txt")