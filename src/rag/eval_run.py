r"""قياس الأداء.
  python src\rag\eval_run.py          -> سريع (من غير LLM): الكيانات + النية + المسار
  python src\rag\eval_run.py --full   -> كامل: الإجابة النهائية (محتاج Ollama شغال)
بيكتب التقرير في data\eval\eval_report.txt"""
import argparse
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from composer import respond  # noqa: E402
from eval_questions import QUESTIONS  # noqa: E402
from pipeline import Pipeline  # noqa: E402

ROOT = HERE.parents[1]
OUT = ROOT / "data" / "eval"
OUT.mkdir(parents=True, exist_ok=True)

ap = argparse.ArgumentParser()
ap.add_argument("--full", action="store_true")
ap.add_argument("--model", default="gemma3:4b")
args = ap.parse_args()


def check_pipeline(x, out):
    f = []
    for key in ("mode", "intent", "children"):
        if key in x and out.get(key) != x[key]:
            f.append(f"{key}: expected {x[key]} got {out.get(key)}")
    if "lang" in x and out["language"] != x["lang"]:
        f.append(f"lang: expected {x['lang']} got {out['language']}")
    names = " ".join(i.upper() for e in out["entities"] for i in e["ingredients"])
    for ing in x.get("ing", []):
        if ing.upper() not in names:
            f.append(f"ingredient {ing} not found (found: {names or 'none'})")
    if x.get("blocked"):
        if not (out["mode"] == "drug" and any(r.get("blocked") for r in out["results"])):
            f.append("expected the product to be blocked")
    return f


def check_answer(x, res):
    f = []
    if "status" in x and res["status"] not in x["status"]:
        f.append(f"status: expected one of {x['status']} got {res['status']}")
    low = res["text"].lower()
    for w in x.get("has", []):
        if w.lower() not in low:
            f.append(f"answer should contain: {w}")
    for w in x.get("no", []):
        if w.lower() in low:
            f.append(f"answer should NOT contain: {w}")
    return f


pipe = Pipeline()
pipe.ret.encode("warmup")
rows = []
t_all = time.time()
errors_in_row = 0
for x in QUESTIONS:
    out = pipe.run(x["q"])
    fails = check_pipeline(x, out)
    answer_fails, status, lat = [], None, 0.0
    if args.full:
        try:
            res = respond(pipe, x["q"], args.model)
            answer_fails = check_answer(x, res)
            status, lat = res["status"], res["latency"]
            errors_in_row = 0
        except Exception as e:  # noqa: BLE001
            status = "error"
            answer_fails = [f"respond() crashed: {type(e).__name__}: {str(e)[:200]}"]
            errors_in_row += 1
    rows.append({"x": x, "pipe_fail": fails, "ans_fail": answer_fails,
                 "status": status, "lat": lat, "got_mode": out["mode"], "got_intent": out["intent"]})
    mark = "OK  " if not fails and not answer_fails else "FAIL"
    print(f"{mark} {x['cat']:12s} {(status or ''):9s} {x['q'][:55]}")
    if errors_in_row >= 3:
        print("\nوقفت: 3 أسئلة ورا بعض فشلوا. اتأكدي إن Ollama شغال (python src\\rag\\check_ollama.py).")
        break

by_cat = defaultdict(lambda: [0, 0, 0])
for r in rows:
    c = by_cat[r["x"]["cat"]]
    c[0] += 1
    c[1] += not r["pipe_fail"]
    c[2] += not r["ans_fail"]

lines = [f"Questions run: {len(rows)} of {len(QUESTIONS)} | model: {args.model if args.full else '(no LLM)'}", ""]
head = f"{'category':14s}{'n':>4s}{'pipeline ok':>13s}" + (f"{'answer ok':>11s}" if args.full else "")
lines.append(head)
tot = [0, 0, 0]
for cat, (n, p, a) in by_cat.items():
    lines.append(f"{cat:14s}{n:4d}{p / n * 100:12.0f}%" + (f"{a / n * 100:10.0f}%" if args.full else ""))
    tot[0] += n
    tot[1] += p
    tot[2] += a
lines.append(f"{'ALL':14s}{tot[0]:4d}{tot[1] / tot[0] * 100:12.0f}%" + (f"{tot[2] / tot[0] * 100:10.0f}%" if args.full else ""))
if args.full:
    lats = sorted((r["lat"] for r in rows if r["lat"]), reverse=True)
    if lats:
        lines.append(f"\nlatency: avg {sum(lats) / len(lats):.1f}s | max {lats[0]:.1f}s")

lines.append("\n=== FAILURES ===")
for r in rows:
    if r["pipe_fail"] or r["ans_fail"]:
        lines.append(f"\n[{r['x']['cat']}] {r['x']['q']}")
        lines.append(f"   got: mode={r['got_mode']} intent={r['got_intent']} status={r['status']}")
        for m in r["pipe_fail"] + r["ans_fail"]:
            lines.append("   - " + m)

report = "\n".join(lines)
(OUT / "eval_report.txt").write_text(report, encoding="utf-8")
print("\n" + report.split("\n=== FAILURES ===")[0])
print(f"\nالتقرير الكامل: {OUT / 'eval_report.txt'}  ({time.time() - t_all:.0f}s)")