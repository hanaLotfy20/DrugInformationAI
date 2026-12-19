import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "data"))
from drug_scope import CORE  # noqa: E402

ZW = re.compile("[\ufeff\u200b\u200c\u200d\u00ad]")
PCT = re.compile(r"\s*\(\d+% of labels\)\s*$")
# رقم تليفون (مع أو من غير شرطات/مسافات): 1-800-222-1222 أو 1 800 222 1222
PHONE = re.compile(
    r"\(?\s*(?:\+?1[-. ]*)?\(?\d{3}(?:\)[-. ]*|[-. ]+)\d{3}[-. ]*\d{4}\s*\)?"
    r"|\(?\s*1[-. ]?800[-. ]?222[-. ]?\d{3,4}\s*\)?"   # رقم السموم بغلطة (1800-222-122)
)
NUM = re.compile(r"\d+\s+\d+/\d+|\d+/\d+|\d+(?:[.,]\d+)?|[½¼¾⅓⅔]")
SPLIT = re.compile(r"\n|[•■♦●▪◦]")
SENT = re.compile(r"(?<=[.!?])\s+")
STARTERS = re.compile(
    r"(?<=[a-z0-9}).,;:]) (?=(?:if swallowed|in case of|keep out of|keep this and|"
    r"quick medical attention|prompt medical attention|it is especially important|"
    r"taking more than|if put in mouth|if accidentally swallowed|if product is swallowed|"
    r"if more than used|do not use on children)\b)")
MARKER = re.compile(r"^also (?:listed|found) in (?:some|other) versions of this label$")
PLACEHOLDER = re.compile(r"\{(?:\d+|d\d+)\}")
AUDIENCE = re.compile(
    r"^(adults?|children|child|infants?|teens?|age|ages|persons?|for|under|over)\b", re.I)
SKIP_KEYS = {"uses", "use", "directions", "direction", "warnings", "warning",
             "drug facts", "other information", "drug facts continued",
             "enter section text here"}
PARA = {"pregnancy_breastfeeding", "overdosage", "keep_out_of_reach"}

_EXTRA = {"naproxen sodium", "diclofenac sodium", "diclofenac potassium", "paracetamol"}
_NAMES = sorted({n.lower() for n in CORE} | _EXTRA, key=len, reverse=True)
DRUG_RE = re.compile(r"\b(" + "|".join(re.escape(n) for n in _NAMES) + r")\b")

TYPOS = (
    ("centre", "center"), ("posion", "poison"), ("pregant", "pregnant"),
    ("preganant", "pregnant"), ("beastfeeding", "breastfeeding"),
    ("indegestion", "ingestion"), ("childen", "children"), ("druns", "drugs"),
    ("therecommended", "the recommended"), ("symtoms", "symptoms"),
    ("in the case of", "in case of"),
    # أخطاء إملائية إضافية لقيناها في النشرات
    ("poisson", "poison"), ("poision", "poison"), ("poisoncontrol", "poison control"),
    ("immediatly", "immediately"), ("accidentially", "accidentally"),
    ("professioinal", "professional"), ("profesional", "professional"),
    ("helth", "health"), ("ahealth", "a health"), ("orbreastfeeding", "or breastfeeding"),
    ("preganent", "pregnant"), ("berfore", "before"), ("topcal", "topical"),
    ("medicatons", "medications"), ("aretaking", "are taking"),
    ("onemedication", "one medication"), ("increasethe", "increase the"),
    ("punction", "puncture"), ("symptons", "symptoms"), ("chlidren", "children"),
    ("beasting feeding", "breastfeeding"), ("bre ast feeding", "breastfeeding"),
    ("breat feeding", "breastfeeding"), ("breatfeeding", "breastfeeding"),
    ("aspiring", "aspirin"), ("it my cause", "it may cause"),
    ("cause problem in the unborn", "cause problems in the unborn"),
    # أخطاء لقيناها في قسم keep_out_of_reach
    ("keep out of of reach", "keep out of reach"),
    ("medical gelp", "medical help"),
    ("reach from children", "reach of children"),
    ("keep our of reach", "keep out of reach"),
    ("serous bums", "serious burns"),
    ("punctured wounds", "puncture wounds"),
)
# تصحيحات تحتاج حدود كلمات
REGEX_TYPOS = (
    (r"\blf\b", "if"),
    (r"\bdont\b", "do not"),
    (r"\bpregnant of\b", "pregnant or"),
    (r"\bkeep out of reach children\b", "keep out of reach of children"),
    (r"\bthe advise\b", "the advice"),
    (r"\blast three months\b", "last 3 months"),
    (r"\bduring last\b", "during the last"),
    (r"°?\s*℃", "°c"),
    (r"\bcontact with (?=poison)", "contact a "),
    (r"\b(?:bre\s*ast|breat|beasting|beast|brest)\s*-?\s*fe+d(?:ing)?\b", "breastfeeding"),
)


def clean_basic(s):
    s = ZW.sub("", s)
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = s.replace("–", "-").replace("—", "-")
    s = re.sub("[\u2010\u2011\u2012\u2212]", "-", s)  # شرطات غريبة (مثلاً داخل أرقام التليفون)
    # علامات ترقيم بالعرض الكامل (：，；) بتبوّظ المفتاح -> نحوّلها لعادية
    s = s.replace("\uff1a", ":").replace("\uff0c", ",").replace("\uff1b", ";")
    s = PCT.sub("", s.strip()).lower()
    s = PHONE.sub(" ", s)
    s = re.sub(r"\b(?:at|call|tel|phone)\s*[:.]?\s*$", "", s.strip())
    s = s.replace("'", "").replace("&", " and ")
    s = re.sub(r"\b(yrs?|hrs?|lbs?|mls?)\.", r"\1", s)
    s = re.sub(r"breast\s*-?\s*fe+d(?:ing)?", "breastfeeding", s)
    s = re.sub(r"breastfeeding(?=[a-z])", "breastfeeding ", s)
    s = re.sub(r"health\s*-?\s*care professional", "health professional", s)
    s = re.sub(r"health profession\b", "health professional", s)
    s = re.sub(r"\bas a health professional\b", "ask a health professional", s)
    for a, b in TYPOS:
        s = s.replace(a, b)
    for pat, rep in REGEX_TYPOS:
        s = re.sub(pat, rep, s)
    s = re.sub(r"\b(?:years?|yrs?)\b", "years", s)
    s = re.sub(r"\b(?:hours?|hrs?)\b", "hours", s)
    s = re.sub(r"([.!?])(?=[a-z])", r"\1 ", s)
    s = re.sub(r"([:;,])(?=[a-z(])", r"\1 ", s)
    return " ".join(s.split())


def numerize(s):
    nums = []

    def repl(m):
        nums.append(m.group(0))
        return "{%d}" % len(nums)

    return NUM.sub(repl, s), nums


def sub_drugs(s):
    drugs = []

    def repl(m):
        n = m.group(1)
        if n not in drugs:
            drugs.append(n)
        return "{d%d}" % (drugs.index(n) + 1)

    return DRUG_RE.sub(repl, s), drugs


def make_key(sentence):
    s, nums = numerize(sentence)
    s = re.sub(r"[,;:!?\"()\[\]*·=/|]", " ", s)
    s = s.replace(".", " ").replace("-", " ")
    s, drugs = sub_drugs(s)
    key = " ".join(s.split())
    key = re.sub(r"^if pregnant or breastfeeding (?=if )", "", key)
    key = re.sub(r" at$", "", key)  # "... right away at" (الرقم اتشال)
    return key, nums, drugs


def raw_lines(body):
    parts = [PCT.sub("", p.strip()) for p in SPLIT.split(body)]
    parts = [p for p in parts if p]
    out, i = [], 0
    while i < len(parts):
        cur, j = parts[i], i
        while cur.count("(") > cur.count(")") and j + 1 < len(parts) and j - i < 3:
            j += 1
            cur += " " + parts[j]
        out.append(cur)
        i = j + 1
    return out


# سطر بيخلص بكلمة معلّقة (a / the / or / contact / poison ...) يبقى الجملة كملت في السطر اللي بعده
DANGLING = re.compile(
    r"\b(?:a|an|the|or|and|to|of|contact|poison|control|get|call|help|medical|with|your)$",
    re.I)


def merge_wrapped(lines):
    """بيلزق السطور المتكسرة: السطر اللي بعده بيبدأ بحرف صغير،
    أو السطر اللي قبله واقف على كلمة معلّقة (contact a / Poison Control)."""
    out = []
    for ln in lines:
        if (out and not re.search(r"[.!?:]$", out[-1])
                and (ln[:1].islower() or DANGLING.search(out[-1]))):
            out[-1] += " " + ln
        else:
            out.append(ln)
    return out


def units_of(line, typ):
    if typ != "directions":
        return [line]
    cells = [c.strip() for c in line.split(" | ")] if " | " in line else [line]
    units = []
    for c in cells:
        if ":" in c:
            left, right = c.split(":", 1)
            if len(left) <= 70 and AUDIENCE.match(left.strip()) and right.strip():
                units += [left.strip(), right.strip()]
                continue
        units.append(c)
    return units


def chunk_keys(chunk, typ):
    """بيرجّع قايمة (مفتاح، أرقام، أسماء أدوية) لكل جملة في الـ chunk بالترتيب."""
    body = chunk["text"].split("\n", 1)[-1]
    lines = raw_lines(body)
    if typ in PARA:
        lines = merge_wrapped(lines)
    out = []
    for line in lines:
        for unit in units_of(line, typ):
            s = clean_basic(unit)
            if not s:
                continue
            parts = SENT.split(s)
            if typ in ("keep_out_of_reach", "overdosage"):
                parts = [q for p in parts for q in STARTERS.split(p)]
            for p in parts:
                key, nums, drugs = make_key(p)
                if len(key) < 2 or MARKER.match(key) or key in SKIP_KEYS:
                    continue
                out.append((key, nums, drugs))
    return out