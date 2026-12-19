import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "nlp"))

from entities import DrugLexicon  # noqa: E402
from intents import INTENT_TYPES, classify  # noqa: E402
from retriever import Retriever, body_key, body_of  # noqa: E402
from symptoms import find_symptoms  # noqa: E402
from text_utils import detect_language, normalize  # noqa: E402

TOP = {"dosage": 3, "interaction": 3, "compare": 1}
OUT_OF_SCOPE_BELOW = 0.45

NSAID = re.compile(
    r"(other|another|any)[^.]{0,80}nsaids?|nsaids?[^.]{0,80}[\(\[](aspirin|ibuprofen|naproxen)",
    re.I,
)
CLASS_OF = {"IBUPROFEN": NSAID, "ASPIRIN": NSAID, "NAPROXEN": NSAID, "DICLOFENAC": NSAID}
INTERACTION_TYPES = {
    "ask_doctor_pharmacist", "do_not_use", "warnings", "ask_doctor",
    "stop_use", "when_using", "other_safety",
}

# ---------- الكبار والأطفال ----------
ADULT_Q = re.compile(r"adult|بالغ|كبار")
NOT_ADULT = re.compile(r"does not contain directions or complete warnings for adult use", re.I)
ADULT_LINE = re.compile(r"\badults?\b|\b(12|18) years? (of age )?(and|or) (over|older)", re.I)
# منتج للأطفال = مكتوب فيه صراحةً إنه للأطفال، أو معلّق/نقط/شراب/إكسير.
# ("liquid filled" كبسولات للكبار، و"solution/liquid" ممكن تكون للكبار، فمش بنعتبرها أطفال)
CHILD_FORM = re.compile(r"suspension|drops|syrup|elixir")


def is_child_chunk(chunk):
    if NOT_ADULT.search(chunk["text"]):
        return True
    return any(CHILD_FORM.search(f) for f in chunk.get("forms", []))


# ---------- التركيز المذكور في السؤال ----------
AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
STRENGTH_Q = re.compile(r"(\d+(?:\.\d+)?)\s*(?:mg|mcg|g|ملجم|ملغ|مجم|ملجرام|جم|جرام)\b", re.I)
BARE_NUM = re.compile(
    r"(?<![\d.])(\d{2,4})(?![\d.])"
    r"(?!\s*(?:years?|yrs?|months?|days?|hours?|hrs?|%|سنه|سنة|سنين|شهر|يوم|ايام|أيام|ساعه|ساعة|مره|مرة))",
    re.I)


def query_strengths(text, dosage=False):
    t = text.translate(AR_DIGITS).lower()
    nums = STRENGTH_Q.findall(t)
    if not nums and dosage:
        nums = BARE_NUM.findall(t)
    return nums


EXTRA_MATCH = {
    "hair_loss": ["hair", "regrow"],
    "dry_eye": ["dry", "lubricant", "irritation", "burning"],
    "red_eye": ["redness"],
    "eye_allergy": ["itching", "allergen", "pollen"],
    "wound": ["cuts", "scrapes", "burns", "infection"],
    "cavities": ["cavities", "decay"],
    "gums_breath": ["gingivitis", "plaque", "gum"],
    "sensitive_teeth": ["sensitiv"],
    "nausea": ["nausea", "motion sickness", "dizziness", "vomiting"],
    "dandruff": ["dandruff", "seborrheic"],
    "fungal": ["athlete", "ringworm", "jock", "fungal", "tinea"],
    "itch_rash": ["itch", "rash", "insect", "bite"],
    "gas": ["gas", "bloating", "pressure"],
    "congestion": ["congestion", "stuffy", "sinus", "nasal"],
    "insomnia": ["sleep"],
    "heartburn": ["heartburn", "acid indigestion", "sour stomach", "upset stomach"],
    "menstrual": ["menstrual", "cramps"],
    "toothache": ["toothache", "tooth"],
    "allergy": ["allerg", "hay fever", "sneez", "runny nose"],
    "cold_flu": ["cold", "flu"],
}


def clean(s):
    return s.lower().replace("\u2019", "").replace("'", "")


def symptom_terms(symptoms):
    terms = set()
    for s in symptoms:
        for k in s["en"] + EXTRA_MATCH.get(s["id"], []):
            terms.add(clean(k))
    return terms


# ---------- التفاعلات ----------
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")


def mention_patterns(other_ings):
    patterns = []
    for ing in other_ings:
        patterns.append(re.compile(re.escape(ing.lower())))
        if ing in CLASS_OF:
            patterns.append(CLASS_OF[ing])
    return patterns


def matched_sentences(body, patterns, limit=3):
    out = []
    for s in SENT_SPLIT.split(body):
        s = s.strip(" •■♦")
        if len(s) < 8:
            continue
        low = s.lower()
        if any(p.search(low) for p in patterns):
            out.append(s[:300])
        if len(out) >= limit:
            break
    return out


def find_mentions(ret, idxs, qvec, other_ings, top=2):
    patterns = mention_patterns(other_ings)
    pool = []
    for i in idxs:
        c = ret.chunks[i]
        if c["type"] not in INTERACTION_TYPES:
            continue
        if any(p.search(body_of(c).lower()) for p in patterns):
            pool.append(i)
    if not pool:
        return []
    sims = ret.emb[pool] @ qvec
    out, seen = [], set()
    for j in np.argsort(-sims):
        c = ret.chunks[pool[j]]
        key = (c["type"], body_key(c))
        if key in seen:
            continue
        seen.add(key)
        out.append({
            "score": float(sims[j]), "chunk": c,
            "sentences": matched_sentences(body_of(c), patterns),
        })
        if len(out) >= top:
            break
    return out


class Pipeline:
    def __init__(self):
        self.lex = DrugLexicon()
        self.ret = Retriever()

    def _strengths(self, idxs):
        seen, out = set(), []
        for i in sorted(idxs, key=lambda j: -self.ret.chunks[j]["n_labels"]):
            c = self.ret.chunks[i]
            if c["type"] != "identity":
                continue
            for s in c["strengths"][:3]:
                if s not in seen:
                    seen.add(s)
                    out.append(s)
            if len(out) >= 8:
                break
        return out

    def _numbers(self, idxs):
        nums = set()
        for i in idxs:
            for s in self.ret.chunks[i]["strengths"]:
                nums.update(re.findall(r"(\d+(?:\.\d+)?)\s*(?:mg|mcg|g)\b", s, re.I))
        return nums

    def run(self, query):
        lang = detect_language(query)
        ents = self.lex.extract(query)
        info = classify(query, len(ents))
        intent = info["intent"]
        adults = bool(ADULT_Q.search(normalize(query)))
        symptoms = find_symptoms(query)
        qnums = query_strengths(query, dosage=(intent == "dosage"))
        out = {
            "query": query, "language": lang, "entities": ents, "intent": intent,
            "children": info["children"], "adults": adults,
            "symptoms": [s["id"] for s in symptoms],
            "query_strengths": qnums,
            "mode": None, "results": [], "combo_products": [],
            "needs_clarification": False, "out_of_scope": False,
        }
        qvec = self.ret.encode(query)

        if ents:
            out["mode"] = "drug"
            types = set(INTENT_TYPES[intent or "general"])
            for e in ents:
                res = {
                    "entity": e, "match": None, "hits": [], "missing_type": False,
                    "mentions_other": None, "mention_hits": [], "audience_note": None,
                    "strength_mismatch": False, "available_strengths": [],
                    "note": e.get("note"), "blocked": bool(e.get("block")),
                }
                out["results"].append(res)
                if res["blocked"]:
                    continue

                idxs, how = self.ret.candidates_for(e["ingredients"])
                res["match"] = how
                res["available_strengths"] = self._strengths(idxs)
                if qnums and idxs:
                    res["strength_mismatch"] = not any(n in self._numbers(idxs) for n in qnums)

                if intent == "dosage":
                    chunks = self.ret.chunks
                    pool = [i for i in idxs if chunks[i]["type"] == "directions"]
                    if info["children"]:
                        pool = [i for i in pool if is_child_chunk(chunks[i])]
                        res["audience_note"] = None if pool else "no_child_dosing"
                    elif adults:
                        pool = [i for i in pool
                                if not NOT_ADULT.search(chunks[i]["text"])
                                and ADULT_LINE.search(body_of(chunks[i]))]
                        res["audience_note"] = None if pool else "no_adult_dosing"
                    hits = self.ret.rank(pool, qvec, types, top=4)
                else:
                    hits = self.ret.rank(idxs, qvec, types, top=TOP.get(intent, 2))

                if not hits and idxs and not res["audience_note"]:
                    res["missing_type"] = True
                    hits = self.ret.rank(idxs, qvec, {"uses", "identity"}, top=2)

                if intent == "interaction":
                    others = [i for o in ents if o is not e for i in o["ingredients"]]
                    if others:
                        mention = find_mentions(self.ret, idxs, qvec, others)
                        res["mention_hits"] = mention
                        res["mentions_other"] = bool(mention)
                        ids = {m["chunk"]["chunk_id"] for m in mention}
                        hits = [h for h in hits if h["chunk"]["chunk_id"] not in ids]
                res["hits"] = hits

            # منتج OTC بيجمع الدوائين بالظبط في تركيبة واحدة؟ (مطابقة تامة بس)
            if intent == "interaction" and len(ents) >= 2 and not any(e.get("block") for e in ents):
                union = sorted({i for e in ents for i in e["ingredients"]})
                idxs_u, how_u = self.ret.candidates_for(union)
                if how_u == "exact":
                    ids = [i for i in idxs_u if self.ret.chunks[i]["type"] == "identity"]
                    ids.sort(key=lambda i: -self.ret.chunks[i]["n_labels"])
                    out["combo_products"] = [
                        {"match": how_u, "chunk": self.ret.chunks[i]} for i in ids[:1]
                    ]

        elif symptoms:
            out["mode"] = "symptom"
            terms = symptom_terms(symptoms)
            ings = []
            for s in symptoms:
                for i in s["ingredients"]:
                    if i not in ings:
                        ings.append(i)
            res = []
            for ing in ings:
                idxs = self.ret.by_set.get(frozenset([ing]), [])
                pool = [i for i in idxs
                        if self.ret.chunks[i]["type"] == "uses"
                        and any(t in clean(body_of(self.ret.chunks[i])) for t in terms)]
                cand = self.ret.rank(pool, qvec, {"uses"}, top=1)
                if not cand:
                    continue
                item = {"ingredient": ing, "hit": cand[0], "extra": []}
                if intent in INTENT_TYPES and intent not in ("uses", "general", "compare"):
                    item["extra"] = self.ret.rank(idxs, qvec, set(INTENT_TYPES[intent]), top=1)
                res.append(item)
            res.sort(key=lambda r: -r["hit"]["score"])
            out["results"] = res[:8]

        else:
            out["mode"] = "open"
            hits = self.ret.global_search(qvec, top=3)
            out["results"] = hits
            out["out_of_scope"] = (not hits) or hits[0]["score"] < OUT_OF_SCOPE_BELOW
            out["needs_clarification"] = not out["out_of_scope"]
        return out