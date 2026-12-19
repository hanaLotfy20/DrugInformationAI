import re

_DIACRITICS = re.compile(r"[\u064B-\u065F\u0670\u0640\u200c\u200d]")
_AR = re.compile(r"[\u0600-\u06FF]")
_LATIN = re.compile(r"[A-Za-z]")

_TRANSLATE = str.maketrans({
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
    "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي",
})

# سوابق عربي بتتلزق بالكلمة (الباراسيتامول، للكلاريتين، بالبروفين...)
_PREFIXES = ("وال", "بال", "كال", "فال", "لل", "ال", "و", "ب", "ل", "ف")


def normalize(text):
    t = _DIACRITICS.sub("", (text or "").lower()).translate(_TRANSLATE)
    t = re.sub(r"[^\w\s]|_", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def has_arabic(token):
    return bool(_AR.search(token))


def arabic_variants(token):
    """الكلمة نفسها أولاً، وبعدها نسخ من غير السوابق."""
    out = [token]
    if has_arabic(token):
        for p in _PREFIXES:
            if token.startswith(p) and len(token) - len(p) >= 3:
                out.append(token[len(p):])
    return list(dict.fromkeys(out))


def detect_language(text):
    ar = len(_AR.findall(text or ""))
    la = len(_LATIN.findall(text or ""))
    if ar == 0:
        return "en"
    return "ar" if ar >= la else "en"