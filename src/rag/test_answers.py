import sys
from collections import Counter
from pathlib import Path

from answer import respond
from pipeline import Pipeline

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "eval"
OUT.mkdir(parents=True, exist_ok=True)

QUESTIONS = [
    "ايه استخدامات الباراسيتامول؟",
    "بنادول بيتاخد لإيه؟",
    "what is ibuprofen used for?",
    "ibuprofen dosage for adults",
    "جرعة الباراسيتامول للاطفال",
    "جرعة بروفين 400",
    "can I take advil and aspirin together?",
    "can I take tylenol with advil?",
    "ينفع اخد مالوكس مع اوميز",
    "ينفع اخد كتافلام مع بروفين؟",
    "هل الاوميبرازول امن للحامل؟",
    "عندي حموضة ايه اخد",
    "عندي صداع وانا حامل",
    "علاج الاسهال",
    "زيرتك ولا تيلفاست احسن للحساسية",
    "can I drink alcohol with acetaminophen",
    "هل ممكن اخده once a day؟",
    "who won the world cup",
]

models = sys.argv[1:] or ["gemma3:4b"]
pipe = Pipeline()

for model in models:
    rows, lines = [], [f"# Answers by {model}\n"]
    for q in QUESTIONS:
        res = respond(pipe, q, model)
        rows.append(res["status"])
        lines.append(f"## {q}")
        lines.append(f"- route={res['route']} | intent={res['intent']} | status={res['status']} "
                     f"| attempts={res['attempts']} | {res['latency']}s")
        if res["reasons"]:
            lines.append(f"- failed checks: {'; '.join(res['reasons'])}")
        lines.append("\n### ANSWER\n")
        lines.append(res["text"])
        if res.get("sources_text") and res["status"] in ("ok", "fallback"):
            lines.append("\n### SOURCES THE MODEL SAW\n")
            lines.append("```\n" + res["sources_text"] + "\n```")
        lines.append("\n---\n")
        print(f"{res['status']:10} {res['latency']:6.1f}s  {q}")
    path = OUT / f"answers_{model.replace(':', '_')}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n[{model}] {dict(Counter(rows))} | saved: {path}\n")