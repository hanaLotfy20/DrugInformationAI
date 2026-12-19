"""واجهة الشات لزميل الويب/الصوت/OCR:

    from api import chat
    r = chat("جرعة الباراسيتامول للاطفال", session_id="user-123")

بترجّع dict فيه: answer, sources, disclaimer, status, language, intent, route,
spoken_text, latency, session_id.
للتجربة في التيرمنال:  python src\\rag\\api.py
"""
import os
import re
import sys
import threading
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from answer import arabic_ratio  # noqa: E402  (بيضيف src/nlp للمسار)
from composer import respond  # noqa: E402
from intents import classify  # noqa: E402
from pipeline import Pipeline  # noqa: E402
from symptoms import find_symptoms  # noqa: E402
from text_utils import normalize  # noqa: E402

MODEL = os.environ.get("DRUG_MODEL", "gemma3:4b")
MAX_SESSIONS = 500
FOLLOWUP_MAX_WORDS = 8

_lock = threading.Lock()
_pipe = None
_sessions = {}

TAG = re.compile(r"\[S\d+\]")
URL = re.compile(r"https?://\S+")
SRC_LINE = re.compile(r"\[S(\d+)\] (.+?) \((\w+)\) - (https?://\S+)")
FOOTER = re.compile(r"\n\n(?:المصادر:|Sources:)\n")
AUDIENCE = re.compile(r"adult|بالغ|كبار")

# لو سؤال المتابعة من غير نية (مثلاً "وللاطفال؟") بنرجع لنية السؤال اللي قبله
INTENT_WORD = {
    "dosage": "جرعة",
    "side_effects": "اعراض جانبية",
    "contraindication": "موانع استخدام",
    "overdose": "جرعة زايدة",
    "pregnancy": "الحمل والرضاعة",
}

ERROR_TEXT = {
    "ar": "حصلت مشكلة تقنية مؤقتة. جرب تاني بعد شوية، ولو المشكلة مستمرة اسأل الصيدلي.",
    "en": "A temporary technical problem occurred. Please try again shortly, or ask a pharmacist.",
}


def _get_pipe():
    global _pipe
    if _pipe is None:
        _pipe = Pipeline()
    return _pipe


def warmup():
    """استدعيها مرة واحدة وقت تشغيل السيرفر علشان أول سؤال ميتأخرش."""
    with _lock:
        _get_pipe().ret.encode("warmup")


def _apply_followup(pipe, question, sess):
    """سؤال قصير من غير اسم دوا ("وللاطفال؟" / "طب والاعراض الجانبية؟")
    بنلزق عليه آخر دوا اتكلموا عنه، وبنرجّع نية السؤال اللي قبله لو مفيش نية."""
    last = sess.get("drug")
    if not last or len(question.split()) > FOLLOWUP_MAX_WORDS:
        return question, False
    if pipe.lex.extract(question) or find_symptoms(question):
        return question, False
    info = classify(question, 0)
    has_intent = info["intent"] not in (None, "general")
    audience = info["children"] or bool(AUDIENCE.search(normalize(question)))
    if not has_intent and not audience:
        return question, False
    parts = []
    if not has_intent:
        # "وللاطفال؟" بعد سؤال استخدامات = بيسأل عن الجرعة/الاستخدام للاطفال
        word = INTENT_WORD.get(sess.get("intent")) or "جرعة"
        parts.append(word)
    parts += [question, last]
    return " ".join(parts), True


def _split(text, lang):
    """بيفصل: النص الأساسي | المصادر | التنبيه الطبي."""
    disclaimer = ""
    i = text.rfind("⚠️")
    if i != -1:
        disclaimer = text[i:].strip()
        text = text[:i].strip()
    sources = []
    m = FOOTER.search(text)
    if m:
        for s in SRC_LINE.finditer(text[m.start():]):
            sources.append({"tag": int(s.group(1)), "drug": s.group(2),
                            "section": s.group(3), "url": s.group(4)})
        text = text[:m.start()].strip()
    return text, sources, disclaimer


def _spoken(body, lang, status):
    """نسخة مناسبة للقراءة بصوت عالي (من غير روابط ولا أرقام مصادر ولا نص إنجليزي لو السؤال عربي)."""
    lines = []
    for raw in body.split("\n"):
        if raw.startswith("[S"):          # عنوان الـ chunk
            continue
        ln = TAG.sub("", URL.sub("", raw)).strip(" •“”\"-*")
        if not ln or ln.startswith("…"):
            continue
        ratio = arabic_ratio(ln)
        if (lang == "ar" and ratio >= 0.6) or (lang != "ar" and ratio < 0.1):
            lines.append(ln)
    spoken = " ".join(lines)[:700]
    if lang == "ar" and status in ("verbatim", "fallback"):
        spoken += " التفاصيل مكتوبة على الشاشة."
    return spoken.strip()


def _remember(pipe, sess, query, res):
    ents = pipe.lex.extract(query)
    if ents:
        sess["drug"] = ents[0]["surface"]
        sess["intent"] = res["intent"]
    elif res["route"] == "symptom":
        # سؤال أعراض جديد: ننسى الدوا القديم علشان "وللاطفال؟" مترتبطش بدوا غلط
        sess.pop("drug", None)
        sess.pop("intent", None)
    if len(_sessions) > MAX_SESSIONS:
        _sessions.pop(next(iter(_sessions)))


def chat(question, session_id=None, model=None):
    t0 = time.time()
    sid = session_id or uuid.uuid4().hex
    question = (question or "").strip()
    base = {"session_id": sid, "answer": "", "sources": [], "disclaimer": "",
            "spoken_text": "", "status": "error", "language": "ar", "intent": None,
            "route": None, "followup": False, "latency": 0.0, "error": None, "text": ""}
    if not question:
        base.update(status="empty", answer="اكتب سؤالك عن الدوا.", text="اكتب سؤالك عن الدوا.")
        return base
    with _lock:
        try:
            pipe = _get_pipe()
            sess = _sessions.setdefault(sid, {})
            q, follow = _apply_followup(pipe, question, sess)
            res = respond(pipe, q, model or MODEL)
            _remember(pipe, sess, q, res)
        except Exception as e:  # noqa: BLE001
            lang = "ar" if re.search(r"[\u0600-\u06FF]", question) else "en"
            base.update(language=lang, answer=ERROR_TEXT[lang], text=ERROR_TEXT[lang],
                        spoken_text=ERROR_TEXT[lang], error=f"{type(e).__name__}: {e}",
                        latency=round(time.time() - t0, 1))
            return base
    body, sources, disclaimer = _split(res["text"], res["language"])
    base.update(answer=body, sources=sources, disclaimer=disclaimer,
                status=res["status"], language=res["language"], intent=res["intent"],
                route=res["route"], followup=follow, text=res["text"],
                spoken_text=_spoken(body, res["language"], res["status"]),
                latency=round(time.time() - t0, 1))
    return base


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print("اكتبي سؤالك (أو exit للخروج). التحميل الأول بياخد شوية...")
    sid = "console"
    while True:
        try:
            q = input("\nسؤال> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if q.lower() in ("exit", "quit", "خروج"):
            break
        r = chat(q, sid)
        print(f"\n[{r['status']} | {r['intent']} | {r['latency']}s | followup={r['followup']}]")
        print(r["text"])
        if r["error"]:
            print("ERROR:", r["error"])