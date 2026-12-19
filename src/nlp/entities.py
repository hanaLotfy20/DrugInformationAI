import difflib
import json
import sys
from pathlib import Path

from coverage import PRODUCT_NOTES
from names_ar import (
    ARABIC_NAMES, AUTO_BRAND_ALLOWLIST, EGYPT_BRANDS, ENGLISH_SYNONYMS,
)
from text_utils import arabic_variants, has_arabic, normalize

ROOT = Path(__file__).resolve().parents[2]
NLP_DIR = ROOT / "data" / "nlp"
sys.path.insert(0, str(ROOT / "src" / "data"))
from drug_scope import CORE  # noqa: E402

FUZZY_CUTOFF = 0.85
PRIORITY = {"egypt_brand": 0, "ingredient": 1, "arabic_name": 1, "synonym": 1, "auto_brand": 2}

# أخطاء إملائية وأسماء تجارية شائعة (من غير ما نلمس names_ar.py)
# المفتاح بيتطابق مع kb_ingredients.json من غير حساسية لحالة الحروف
EXTRA_ALIASES = {
    "ACETAMINOPHEN": [
        "باستيمول", "الباستيمول", "باراستامول", "باراسيتمول", "باسيتامول",
        "بنادول", "بانادول", "الباراسيتامول", "paracetamol", "panadol",
    ],
    "IBUPROFEN": ["بروفين", "بروفن", "ابوبروفين", "ايبوبروفن"],
}


class DrugLexicon:
    def __init__(self):
        kb_path = NLP_DIR / "kb_ingredients.json"
        brand_path = NLP_DIR / "brand_index.json"
        if not kb_path.exists() or not brand_path.exists():
            raise SystemExit("شغّلي الأول: python src\\nlp\\build_brand_index.py")
        self.kb = set(json.loads(kb_path.read_text(encoding="utf-8")))
        self.notes = {normalize(k): v for k, v in PRODUCT_NOTES.items()}
        self.phrases = {}   # عبارة بعد التطبيع -> (ingredients, source)
        self.missing_arabic = []

        for ing in CORE:
            if ing in self.kb:
                self._add(ing, [ing], "ingredient")
                if ing not in ARABIC_NAMES:
                    self.missing_arabic.append(ing)
        for ing, names in ARABIC_NAMES.items():
            if ing in self.kb:
                for n in names:
                    self._add(n, [ing], "arabic_name")
        for names, ings in EGYPT_BRANDS:
            if all(i in self.kb for i in ings):
                for n in names:
                    self._add(n, ings, "egypt_brand")
        for phrase, ings in ENGLISH_SYNONYMS.items():
            if all(i in self.kb for i in ings):
                self._add(phrase, ings, "synonym")

        # الأخطاء الإملائية الشائعة
        kb_upper = {k.upper(): k for k in self.kb}
        for ing, names in EXTRA_ALIASES.items():
            real = kb_upper.get(ing.upper())
            if real:
                for n in names:
                    self._add(n, [real], "arabic_name")

        brands = json.loads(brand_path.read_text(encoding="utf-8"))
        self.auto_brands = 0
        for tok, v in brands.items():
            if tok not in AUTO_BRAND_ALLOWLIST:
                continue
            if all(i in self.kb for i in v["ingredients"]):
                self._add(tok, v["ingredients"], "auto_brand")
                self.auto_brands += 1

        self.max_words = min(4, max(len(k.split()) for k in self.phrases))
        self.fuzzy_keys = [k for k in self.phrases if " " not in k and len(k) >= 5]

    def _add(self, phrase, ingredients, source):
        key = normalize(phrase)
        if not key:
            return
        ings = tuple(sorted(set(ingredients)))
        old = self.phrases.get(key)
        if old is None or PRIORITY[source] < PRIORITY[old[1]]:
            self.phrases[key] = (ings, source)

    def _lookup(self, window):
        for v in arabic_variants(window[0]):
            key = " ".join([v] + window[1:])
            if key in self.phrases:
                return key
        return None

    def _fuzzy(self, token):
        variants = list(arabic_variants(token))
        if not has_arabic(token) and "ph" in token:
            variants.append(token.replace("ph", "f"))   # ibuprophen -> ibuprofen
        for v in variants:
            pool = [k for k in self.fuzzy_keys
                    if has_arabic(k) == has_arabic(v) and abs(len(k) - len(v)) <= 2]
            m = difflib.get_close_matches(v, pool, n=1, cutoff=FUZZY_CUTOFF)
            if m:
                return m[0], difflib.SequenceMatcher(None, v, m[0]).ratio()
        return None, 0.0

    def _entity(self, pos, surface, key, fuzzy, score):
        ings, source = self.phrases[key]
        note = self.notes.get(key)
        e = {"pos": pos, "surface": surface, "ingredients": list(ings),
             "source": source, "fuzzy": fuzzy, "score": round(score, 2),
             "note": note["note"] if note else None,
             "block": bool(note and note["block"])}
        if fuzzy:
            e["matched"] = key
        return e

    def extract(self, query):
        tokens = normalize(query).split()
        used = [False] * len(tokens)
        found = []

        for n in range(self.max_words, 0, -1):
            for i in range(len(tokens) - n + 1):
                if any(used[i:i + n]):
                    continue
                key = self._lookup(tokens[i:i + n])
                if key:
                    found.append(self._entity(i, " ".join(tokens[i:i + n]), key, False, 1.0))
                    for j in range(i, i + n):
                        used[j] = True

        for i, tok in enumerate(tokens):
            if used[i] or len(tok) < 5 or tok.isdigit():
                continue
            key, score = self._fuzzy(tok)
            if key:
                found.append(self._entity(i, tok, key, True, score))
                used[i] = True

        found.sort(key=lambda e: e["pos"])
        unique, seen = [], set()
        for e in found:
            k = tuple(e["ingredients"])
            if k not in seen:
                seen.add(k)
                unique.append(e)
        return unique

    def report(self):
        print("Lexicon phrases:", len(self.phrases), "| allowed auto brands:", self.auto_brands)
        bad = [i for i in ARABIC_NAMES if i not in self.kb]
        print("Arabic-name keys NOT in the KB (typo?):", bad or "none")
        print(f"Core ingredients in KB with no Arabic name yet ({len(self.missing_arabic)}):",
              ", ".join(sorted(self.missing_arabic)) or "none")