"""مُركِّب إجابات الاستخدامات من جدول الترجمات (من غير LLM).
بيستخدم بس الـ chunks اللي كل جملها ليها ترجمة؛ لو مفيش، بيرجع لـ answer.respond (gemma) زي الأول.
الاستخدام:  from composer import respond   (نفس شكل answer.respond(pipe, query, model))"""
import importlib
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import answer as A  # noqa: E402  (بيضيف src/nlp للمسار)
import phrase_lib as pl  # noqa: E402

NLP_DIR = HERE.parents[0] / "nlp"

# عناوين جُمل (بتتبعها بنود) مش موجودة كجمل كاملة في الجدول
HEADS = {
    "temporarily relieves": "بيخفف مؤقتاً:",
    "relieves": "بيخفف:",
    "temporarily relieves these symptoms": "بيخفف مؤقتاً الأعراض دي:",
    "temporarily relieves minor aches and pains": "بيخفف مؤقتاً الآلام والأوجاع البسيطة الناتجة عن:",
    "for the temporary relief of": "للتخفيف المؤقت من:",
    "temporarily relieves minor aches and pains due to": "بيخفف مؤقتاً الآلام والأوجاع البسيطة الناتجة عن:",
}

_table = None
PH = re.compile(r"\{(d?)(\d+)\}")


def get_table():
    global _table
    if _table is None:
        table = dict(HEADS)
        for p in sorted(NLP_DIR.glob("phrases_ar*.py")):
            try:
                m = importlib.import_module(p.stem)
            except Exception:  # noqa: BLE001
                continue
            for v in vars(m).values():
                if (isinstance(v, dict) and len(v) > 20
                        and all(isinstance(k, str) and isinstance(x, str) for k, x in list(v.items())[:5])):
                    table.update(v)
        _table = table
    return _table


def fill(t, nums, drugs):
    bad = []

    def rep(m):
        lst = drugs if m.group(1) else nums
        i = int(m.group(2)) - 1
        if i >= len(lst):
            bad.append(1)
            return ""
        return lst[i].title() if m.group(1) else lst[i]

    out = PH.sub(rep, t)
    return None if bad else out


SENT_START = ("بي", "للتخفيف", "لعلاج", "إسعاف", "للاستخدام", "تنظيف", "للمساعدة", "للتحكم", "تحذير")


def kind_of(t):
    t = t.strip()
    if t.endswith(":"):
        return "head"
    if t[-1] in ".!?؟" or t.startswith(SENT_START):
        return "sent"
    return "item"


def tr_part(part, table):
    """list of (kind, text) | [] لو الجزء بيتتجاهل | None لو مفيش ترجمة."""
    key, nums, drugs = pl.make_key(part)
    if len(key) < 2 or pl.MARKER.match(key) or key in pl.SKIP_KEYS:
        return []
    t = table.get(key)
    if t is not None:
        f = fill(t, nums, drugs)
        return None if f is None else [(kind_of(f), f)]
    if ":" in part:
        head, rest = part.split(":", 1)
        hk, hn, hd = pl.make_key(head)
        ht = table.get(hk)
        if ht is not None and rest.strip():
            hf = fill(ht, hn, hd)
            items = []
            for raw in re.split(r"[,;]", rest):
                raw = re.sub(r"^\s*(?:and|or)\s+", "", raw.strip())
                if not raw:
                    continue
                ik, inn, idd = pl.make_key(raw)
                it = table.get(ik)
                fi = fill(it, inn, idd) if it is not None else None
                if hf is None or fi is None:
                    return None
                items.append(fi.rstrip(".:"))
            if items:
                return [("sent", hf.rstrip(":").rstrip() + ": " + "، ".join(items) + ".")]
    return None


def translate_chunk(chunk, table):
    body = chunk["text"].split("\n", 1)[-1]
    units = []
    for line in pl.raw_lines(body):
        for unit in pl.units_of(line, "uses"):
            s = pl.clean_basic(unit)
            if not s:
                continue
            for part in pl.SENT.split(s):
                r = tr_part(part, table)
                if r is None:
                    return None
                units += r
    return units or None


def group(units):
    out, head, items = [], None, []

    def flush():
        nonlocal head, items
        if head is not None or items:
            if head is None:
                out.append("بيُستخدم لـ: " + "، ".join(items) + ".")
            elif items:
                out.append(head.rstrip(":").rstrip() + ": " + "، ".join(items) + ".")
            else:
                out.append(head.rstrip(":").rstrip() + ".")
        head, items = None, []

    for kind, text in units:
        if kind == "head":
            flush()
            head = text
        elif kind == "sent":
            flush()
            out.append(text if text.rstrip()[-1] in ".!?؟" else text.rstrip() + ".")
        else:
            items.append(text.rstrip(".:"))
    flush()
    return out


def _try_compose(pipe, query, r, t0):
    lang = r["language"]
    if lang != "ar" or r["mode"] != "drug":
        return None
    intent = r["intent"] or "general"
    if intent not in ("uses", "general") or not r["results"]:
        return None
    if any(it["blocked"] for it in r["results"]):
        return None
    table = get_table()
    qvec = pipe.ret.encode(query)
    sources, tags, notes, blocks = A.Sources(), [], [], []
    for it in r["results"]:
        e = it["entity"]
        name = A.display_name(e["ingredients"], lang)
        if it["note"]:
            notes.append("• " + A.note_text(it["note"], lang))
        elif (e["source"] in ("egypt_brand", "auto_brand")
              and A.normalize(e["surface"]) != A.normalize(name)):
            notes.append("• " + A.msg("brand_note", lang, brand=e["surface"], name=name))
        idxs, _ = pipe.ret.candidates_for(e["ingredients"])
        hits = pipe.ret.rank(idxs, qvec, {"uses"}, top=8)
        chosen = []
        for h in hits:
            units = translate_chunk(h["chunk"], table)
            if units:
                chosen.append((h["chunk"], group(units)))
            if len(chosen) >= 2:
                break
        if not chosen:
            return None
        seen, lines = set(), []
        for chunk, bullets in chosen:
            tag = sources.add(chunk, None, 1000)
            tags.append(tag)
            for b in bullets:
                if b not in seen:
                    seen.add(b)
                    lines.append(f"• {b} [S{tag}]")
        blocks.append(f"استخدامات {name} حسب نشرة الدواء:\n" + "\n".join(lines[:8]))
    parts = []
    if notes:
        parts.append("\n".join(notes))
    parts.append("\n\n".join(blocks))
    parts.append(A.sources_footer(sources, tags, lang))
    res = {"query": query, "language": lang, "route": r["mode"], "intent": r["intent"],
           "model": "composer", "reasons": [], "attempts": 0, "sources_text": ""}
    return A.finish(res, "\n\n".join(parts), t0, "composed", lang, medical=True)


def respond(pipe, query, model):
    t0 = time.time()
    r = pipe.run(query)
    out = _try_compose(pipe, query, r, t0)
    return out if out is not None else A.respond(pipe, query, model)