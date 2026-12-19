
import re
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "nlp"))

from coverage import PRODUCT_NOTES  # noqa: E402
from names_ar import ARABIC_NAMES  # noqa: E402
from text_utils import normalize  # noqa: E402

OLLAMA_URL = "http://localhost:11434/api/chat"
LINK = "https://dailymed.nlm.nih.gov/dailymed/lookup.cfm?setid="
NOTE_AR = {v["note"]: v.get("note_ar") for v in PRODUCT_NOTES.values()}
LANG_NAME = {"ar": "simple, clear Modern Standard Arabic", "en": "English"}

# أسئلة بنعرض فيها نص النشرة حرفياً (من غير LLM)
VERBATIM = {"dosage", "pregnancy", "contraindication", "side_effects", "overdose"}

MSG = {
    "disclaimer": {
        "ar": "⚠️ المعلومات دي من نشرات أدوية أمريكية بدون روشتة (FDA/DailyMed) للتوعية فقط، وليست بديلاً عن الصيدلي أو الطبيب. راجع نشرة العلبة اللي معاك.",
        "en": "⚠️ This information comes from US over-the-counter drug labels (FDA/DailyMed) for awareness only. It does not replace a pharmacist or doctor. Check the leaflet of your own pack.",
    },
    "out_of_scope": {
        "ar": "أنا مساعد معلومات عن أدوية الـ OTC (بدون روشتة) فقط، ومقدرش أجاوب على السؤال ده.",
        "en": "I only provide information about over-the-counter (OTC) drug labels, so I can't answer this question.",
    },
    "clarify": {
        "ar": "ممكن توضح تقصد أنهي دوا؟ اكتب اسم الدوا أو اسمه التجاري.",
        "en": "Which medicine do you mean? Please type the drug name or brand name.",
    },
    "no_data": {
        "ar": "المعلومة دي مش موجودة في نشرات الأدوية اللي عندي. اسأل الصيدلي أو الطبيب.",
        "en": "This information is not in the drug labels I have. Please ask a pharmacist or doctor.",
    },
    "blocked": {
        "ar": "معنديش معلومات موثقة عن المنتج ده.",
        "en": "I don't have verified information about this product.",
    },
    "blocked_interaction": {
        "ar": "ومن غير معلومات عن المنتج ده مقدرش أقول حاجة عن الجمع بينه وبين الدوا التاني. اسأل الصيدلي أو الطبيب.",
        "en": "Without information about that product I cannot say anything about combining it with the other drug. Please ask a pharmacist or doctor.",
    },
    "brand_note": {
        "ar": "ملاحظة: ذكرت الاسم التجاري «{brand}». المعلومات دي عن المادة الفعالة ({name}) من نشرات أمريكية، مش من نشرة المنتج نفسه.",
        "en": "Note: you mentioned the brand «{brand}». This information is about its active ingredient ({name}) from US labels, not the leaflet of that exact product.",
    },
    "no_child": {
        "ar": "مفيش جرعة للأطفال لهذا الدوا في بياناتي. اسأل الصيدلي أو الطبيب.",
        "en": "I have no children's dosing for this drug in my data. Please ask a pharmacist or doctor.",
    },
    "no_adult": {
        "ar": "مفيش جرعة للكبار لهذا الدوا في بياناتي. اسأل الصيدلي أو الطبيب.",
        "en": "I have no adult dosing for this drug in my data. Please ask a pharmacist or doctor.",
    },
    "strength": {
        "ar": "ملاحظة: التركيز {asked} ملجم مش موجود في بياناتي، فمش هعرض جرعة. التراكيز الموجودة عندي: {avail}. اسأل الصيدلي أو الطبيب عن الجرعة المناسبة لمنتجك.",
        "en": "Note: the {asked} mg strength is not in my data, so I will not show a dose. Strengths I have: {avail}. Please ask a pharmacist or doctor about the right dose for your product.",
    },
    "dosage_intro": {
        "ar": "جرعة {name} زي ما هي مكتوبة في النشرة (بالإنجليزي). الجرعة بتختلف حسب التركيز والشكل، فتأكد إن منتجك مطابق للعنوان فوق كل نص:",
        "en": "{name} dosage exactly as written on the label. Doses depend on strength and form, so make sure your product matches the title above each text:",
    },
    "preg_intro": {
        "ar": "نشرة {name} بتقول عن الحمل والرضاعة (بالإنجليزي):",
        "en": "The {name} label says about pregnancy and breast-feeding:",
    },
    "section_intro": {
        "ar": "{name}: النص من النشرة (بالإنجليزي):",
        "en": "{name}: label text:",
    },
    "inter_mention": {
        "ar": "نشرة {a} بتذكر {b} (أو فئته) في الجمل دي (من النشرة بالإنجليزي):",
        "en": "The {a} label mentions {b} (or its drug class) in these sentences:",
    },
    "inter_nomention": {
        "ar": "نشرات {a} اللي عندي مش بتذكر {b} ولا فئته.",
        "en": "The {a} labels I have do not mention {b} or its drug class.",
    },
    "inter_end": {
        "ar": "ده بيعكس المكتوب في النشرات بس، وليس حكماً على الجمع بين الدوائين. اسأل الصيدلي أو الطبيب قبل الجمع بينهم.",
        "en": "This only reflects what the labels say; it is not a judgement on combining the drugs. Ask a pharmacist or doctor before combining them.",
    },
    "no_mention": {
        "ar": "نشرات الأدوية اللي عندي لـ {names} مش بتتكلم عن استخدامهم مع بعض. اسأل الصيدلي أو الطبيب قبل ما تجمع بينهم.",
        "en": "The drug labels I have for {names} do not discuss taking them together. Please ask a pharmacist or doctor before combining them.",
    },
    "combo_note": {
        "ar": "في منتج OTC أمريكي بيحتوي على الدوائين معاً في نفس العلبة [S{tag}]، لكن ده مش معناه إن أخد علبتين منفصلتين مع بعض مناسب.",
        "en": "A US OTC product containing both drugs together in one pack exists [S{tag}], but this does not mean that taking two separate packs together is appropriate.",
    },
    "compare_note": {
        "ar": "النشرات مش بتقارن الأدوية ولا بترتبها. اختيار الأنسب بيحتاج الصيدلي أو الطبيب.",
        "en": "Labels do not compare or rank drugs. Choosing the right one needs a pharmacist or doctor.",
    },
    "extra_intro": {
        "ar": "تفاصيل إضافية من النشرات (بالإنجليزي):",
        "en": "More details from the labels:",
    },
    "fallback_intro": {
        "ar": "ده النص الأصلي من نشرة الدواء (بالإنجليزي):",
        "en": "Original label text:",
    },
}

SYSTEM = """You are a drug information assistant. You rewrite information taken from the SOURCES (US over-the-counter drug labels) for the user.
RULES:
1. Use ONLY the SOURCES. Never add facts, numbers, doses, drug names or advice that are not in the SOURCES. Translate faithfully.
2. After every bullet add its source tag, one tag per bracket, for example [S1][S2]. Never write [S1, S2].
3. Write ENTIRELY in {lang_name}. Keep drug names in English in parentheses. Keep numbers exactly as in the SOURCES, written with Western digits.
4. Never say that a drug is "safe", "OK" or has "no interactions". Never say a label "prohibits" or "forbids" something unless the SOURCE says so.
5. Do not mention strengths or dosage forms unless the question asks about them. Do not mention any product or brand that is not in the SOURCES.
6. If the user asks which product is better, do NOT recommend one. Only describe what each label says.
7. At most 6 short bullets. No greeting. No disclaimer.
8. If the SOURCES do not answer the question, reply exactly: NO_ANSWER"""

CITE_GROUP = re.compile(r"\[\s*S\d+(?:\s*[,،;]\s*S?\d+)*\s*\]")
NUM = re.compile(r"\d+(?:\.\d+)?")
AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
FORBIDDEN = re.compile(
    r"\bsafe\b|\bsafely\b|no interactions?\b|no known interactions?\b|"
    r"\bامن\b|\bامنه\b|\bامنا\b|\bبامان\b|\bمامون\b|\bمامونه\b|"
    r"لا يوجد تفاعل|لا توجد تفاعلات|مفيش تفاعل|مفيش خطر|لا خطر"
)


def msg(key, lang, **kw):
    return MSG[key]["ar" if lang == "ar" else "en"].format(**kw)


def note_text(note, lang):
    if lang == "ar" and NOTE_AR.get(note):
        return NOTE_AR[note]
    return note


def display_name(ings, lang):
    en = " + ".join(i.title() for i in ings)
    if lang != "ar":
        return en
    ar = [ARABIC_NAMES[i][0] for i in ings if i in ARABIC_NAMES]
    return f"{' + '.join(ar)} ({en})" if ar and len(ar) == len(ings) else en


def header_of(chunk):
    return chunk["text"].split("\n", 1)[0].strip("[]")


def body_of(chunk):
    return chunk["text"].split("\n", 1)[-1]


def clip(text, limit):
    if len(text) <= limit:
        return text
    cut = text[:limit]
    if "\n" in cut:
        cut = cut[: cut.rfind("\n")]
    return cut + "\n…"


def cited_tags(text):
    tags = set()
    for m in CITE_GROUP.finditer(text):
        tags.update(int(n) for n in re.findall(r"\d+", m.group()))
    return tags


def normalize_cites(text):
    def repl(m):
        return "".join(f"[S{n}]" for n in re.findall(r"\d+", m.group()))
    return CITE_GROUP.sub(repl, text)


def arabic_ratio(text):
    letters = [c for c in CITE_GROUP.sub(" ", text) if c.isalpha()]
    if not letters:
        return 0.0
    return sum("\u0600" <= c <= "\u06FF" for c in letters) / len(letters)


class Sources:
    def __init__(self):
        self.items = []
        self.ids = {}

    def add(self, chunk, sentences=None, limit=1000):
        cid = chunk["chunk_id"]
        if cid in self.ids:
            return self.ids[cid]
        tag = len(self.items) + 1
        self.items.append({"tag": tag, "chunk": chunk, "sentences": sentences or [], "limit": limit})
        self.ids[cid] = tag
        return tag

    def render(self):
        parts = []
        for it in self.items:
            c = it["chunk"]
            block = [f"[S{it['tag']}] {header_of(c)}"]
            if it["sentences"]:
                block.append("Key sentences quoted from this label: " + " | ".join(it["sentences"]))
            block.append(clip(body_of(c), it["limit"]))
            parts.append("\n".join(block))
        return "\n\n".join(parts)


def call_llm(model, system, user, timeout=600):
    """Send a grounded prompt to Ollama and print useful diagnostics on failure."""

    if "qwen3" in model.lower():
        user = user + "\n/no_think"

    payload = {
        "model": model,
        "stream": False,
        "think": False,
        "keep_alive": "10m",
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "options": {
            "temperature": 0,
            "num_ctx": 6144,
            "num_predict": 500,
        },
    }

    try:
        r = requests.post(
            OLLAMA_URL,
            json=payload,
            timeout=timeout
        )

        # بعض إصدارات Ollama أو الموديلات لا تدعم think.
        if r.status_code == 400 and "think" in r.text.lower():
            print("Ollama rejected the 'think' parameter; retrying without it...")
            payload.pop("think", None)

            r = requests.post(
                OLLAMA_URL,
                json=payload,
                timeout=timeout
            )

        if not r.ok:
            print("\n========== OLLAMA ERROR ==========")
            print("Model:", model)
            print("HTTP Status:", r.status_code)
            print("Response:", r.text[:3000])
            print("System prompt length:", len(system))
            print("User prompt length:", len(user))
            print("Context size:", payload["options"]["num_ctx"])
            print("==================================\n")

        r.raise_for_status()

    except requests.ConnectionError as exc:
        raise RuntimeError(
            "Ollama مش شغال. افتحي تطبيق Ollama وجربي تاني."
        ) from exc

    except requests.Timeout as exc:
        raise RuntimeError(
            f"Ollama اتأخر في الرد لأكتر من {timeout} ثانية."
        ) from exc

    try:
        response_data = r.json()
        text = response_data["message"]["content"]

    except (ValueError, KeyError, TypeError) as exc:
        raise RuntimeError(
            "Ollama رجّع استجابة غير متوقعة. Response: " + r.text[:1000]
        ) from exc

    return re.sub(
        r"<think>.*?</think>",
        "",
        text,
        flags=re.S
    ).strip()


def numbers_not_in(reply, allowed_text):
    clean_reply = CITE_GROUP.sub(" ", reply)
    clean_reply = re.sub(r"(?m)^\s*\d+[\.\)]\s+", "", clean_reply)
    nums = NUM.findall(clean_reply.translate(AR_DIGITS))
    allowed = set(NUM.findall(allowed_text.translate(AR_DIGITS)))
    return [n for n in nums if n not in allowed]


def validate(text, sources, query, facts, lang):
    reasons = []
    cites = cited_tags(text)

    if not cites:
        reasons.append("no citations [S#]")

    if any(n < 1 or n > len(sources.items) for n in cites):
        reasons.append("citation to a source that does not exist")

    bad = numbers_not_in(
        text,
        sources.render() + " " + query + " " + " ".join(facts)
    )

    if bad:
        reasons.append(
            "numbers not found in the sources: "
            + ", ".join(sorted(set(bad)))
        )

    if FORBIDDEN.search(normalize(text)):
        reasons.append('used a forbidden claim word ("safe" / no interactions)')

    ratio = arabic_ratio(text)

    if lang == "ar" and ratio < 0.35:
        reasons.append("answer is not written in Arabic")

    if lang != "ar" and ratio > 0.1:
        reasons.append("answer is not written in English")

    if len(text.strip()) < 20:
        reasons.append("answer too short")

    return reasons


def build_user(query, intent, facts, sources):
    lines = [
        f"QUESTION: {query}",
        f"INTENT: {intent or 'general'}"
    ]

    if facts:
        lines.append("FACTS (verified by the system):")
        lines += [f"- {f}" for f in facts]

    lines.append("SOURCES:")
    lines.append(sources.render())

    return "\n".join(lines)


def generate(model, query, intent, facts, sources, lang):
    system = SYSTEM.format(
        lang_name=LANG_NAME["ar" if lang == "ar" else "en"]
    )

    user = build_user(query, intent, facts, sources)
    reasons = []

    for attempt in range(2):
        prompt = user

        if attempt:
            prompt += (
                "\n\nREMINDER: your previous answer broke these rules: "
                + "; ".join(reasons)
                + ". Rewrite it following ALL rules strictly."
            )

        text = call_llm(model, system, prompt)

        if "NO_ANSWER" in text:
            return "NO_ANSWER", [], attempt

        text = normalize_cites(text)
        reasons = validate(text, sources, query, facts, lang)

        if not reasons:
            return text, [], attempt

    return None, reasons, 1


def sources_footer(sources, tags, lang):
    lines = ["المصادر:" if lang == "ar" else "Sources:"]

    for t in sorted(set(tags)):
        if 1 <= t <= len(sources.items):
            c = sources.items[t - 1]["chunk"]
            name = " + ".join(i.title() for i in c["ingredients"])
            lines.append(
                f"[S{t}] {name} ({c['type']}) - {LINK}{c['source_setid']}"
            )

    return "\n".join(lines)


def render_block(tag, chunk, limit):
    return f"[S{tag}] {header_of(chunk)}\n{clip(body_of(chunk), limit)}"


def finish(res, text, t0, status, lang, medical=False):
    if medical:
        text = text + "\n\n" + msg("disclaimer", lang)

    res.update({
        "text": text,
        "status": status,
        "latency": round(time.time() - t0, 1)
    })

    return res


def verbatim_for(item, sources, lang, intent, tags):
    """نص النشرة حرفياً لدوا واحد. بيرجّع قايمة سطور."""

    name = display_name(item["entity"]["ingredients"], lang)
    hits = item["hits"]

    if not hits:
        return []

    if intent == "dosage":
        lines = [msg("dosage_intro", lang, name=name)]
        seen = set()

        for h in hits:
            c = h["chunk"]
            key = (
                tuple(c.get("strengths", [])),
                tuple(c.get("forms", []))
            )

            if key in seen:
                continue

            seen.add(key)
            tag = sources.add(c, None, 1500)
            tags.append(tag)
            lines.append(render_block(tag, c, 1500))

            if len(seen) >= 2:
                break

        return lines

    if intent == "pregnancy":
        lines = [msg("preg_intro", lang, name=name)]
        hits = hits[:1]
        limit = 900

    else:
        lines = [msg("section_intro", lang, name=name)]
        hits = hits[:2]
        limit = 900

    for h in hits:
        tag = sources.add(h["chunk"], None, limit)
        tags.append(tag)
        lines.append(render_block(tag, h["chunk"], limit))

    return lines


def interaction_for(r, items, sources, lang, tags):
    """التفاعلات: جمل النشرة نفسها بإطار ثابت. بيرجّع قايمة سطور."""

    lines = []

    for it in items:
        a = display_name(it["entity"]["ingredients"], lang)

        others = [
            o["entity"]["ingredients"]
            for o in r["results"]
            if o is not it
        ]

        b = " / ".join(display_name(x, lang) for x in others)

        if it["mentions_other"]:
            lines.append(msg("inter_mention", lang, a=a, b=b))
            seen = set()

            for m in it["mention_hits"]:
                tag = sources.add(m["chunk"], m.get("sentences"), 900)
                tags.append(tag)

                for s in m.get("sentences", [])[:3]:
                    k = normalize(s)

                    if "allerg" in s.lower() or k in seen:
                        continue

                    seen.add(k)
                    lines.append(f"• “{s}” [S{tag}]")

        else:
            lines.append(msg("inter_nomention", lang, a=a, b=b))

    for combo in r.get("combo_products", []):
        tag = sources.add(combo["chunk"], None, 600)
        tags.append(tag)
        lines.append(msg("combo_note", lang, tag=tag))

    lines.append(msg("inter_end", lang))

    return lines


def respond(pipe, query, model):
    t0 = time.time()
    r = pipe.run(query)

    lang = r["language"]
    intent = r["intent"] or "general"

    res = {
        "query": query,
        "language": lang,
        "route": r["mode"],
        "intent": r["intent"],
        "model": model,
        "reasons": [],
        "attempts": 0,
        "sources_text": ""
    }

    sources, tags, notes = Sources(), [], []

    if r["mode"] == "open":
        return finish(
            res,
            msg("out_of_scope" if r["out_of_scope"] else "clarify", lang),
            t0,
            "fixed",
            lang
        )

    # ======================= أدوية مذكورة بالاسم =======================

    if r["mode"] == "drug":
        usable = []

        for item in r["results"]:
            e = item["entity"]
            name = display_name(e["ingredients"], lang)

            if item["blocked"]:
                notes.append(
                    f"• {name}: {msg('blocked', lang)} {note_text(e['note'], lang)}"
                )
                continue

            if item["note"]:
                notes.append("• " + note_text(item["note"], lang))

            elif (
                e["source"] in ("egypt_brand", "auto_brand")
                and normalize(e["surface"]) != normalize(name)
            ):
                notes.append(
                    "• " + msg("brand_note", lang, brand=e["surface"], name=name)
                )

            usable.append(item)

        blocked_any = any(it["blocked"] for it in r["results"])

        if intent == "interaction" and blocked_any:
            text = "\n".join(notes) + "\n\n" + msg(
                "blocked_interaction", lang
            )
            return finish(res, text, t0, "fixed", lang, medical=True)

        if not usable:
            return finish(
                res,
                "\n".join(notes) or msg("no_data", lang),
                t0,
                "fixed",
                lang,
                medical=True
            )

        body_lines = []

        # ---------- تفاعلات ----------

        if intent == "interaction":
            two_drugs = (
                len(usable) >= 2
                and all(it["mentions_other"] is not None for it in usable)
            )

            if two_drugs:
                if (
                    not any(it["mentions_other"] for it in usable)
                    and not r.get("combo_products")
                ):
                    names = " / ".join(
                        display_name(it["entity"]["ingredients"], lang)
                        for it in usable
                    )
                    body_lines.append(msg("no_mention", lang, names=names))

                else:
                    body_lines += interaction_for(
                        r, usable, sources, lang, tags
                    )

            else:
                # دوا واحد (كحول، أكل...): نص النشرة
                for it in usable:
                    body_lines += verbatim_for(
                        it, sources, lang, "side_effects", tags
                    )

        # ---------- أقسام بنعرضها حرفياً ----------

        elif intent in VERBATIM:
            for it in usable:

                if intent == "dosage" and it["strength_mismatch"]:
                    notes.append(
                        "• " + msg(
                            "strength",
                            lang,
                            asked=" / ".join(r["query_strengths"]),
                            avail="; ".join(it["available_strengths"][:5])
                        )
                    )
                    continue

                if it["audience_note"] and not it["hits"]:
                    notes.append(
                        "• " + msg(
                            "no_child"
                            if it["audience_note"] == "no_child_dosing"
                            else "no_adult",
                            lang
                        )
                    )
                    continue

                lines = verbatim_for(
                    it, sources, lang, intent, tags
                )

                if lines:
                    body_lines += lines
                else:
                    body_lines.append(msg("no_data", lang))

        # ---------- استخدامات / مقارنة: LLM بتحقق ----------

        else:
            for it in usable:
                for h in it["hits"][:2]:
                    sources.add(h["chunk"], None, 900)

            facts = []

            if r["children"]:
                facts.append("The user is asking about children.")

            if r["adults"]:
                facts.append("The user is asking about adults.")

            if not sources.items:
                return finish(
                    res,
                    "\n".join(notes) or msg("no_data", lang),
                    t0,
                    "fixed",
                    lang,
                    medical=True
                )

            res["sources_text"] = sources.render()

            text, reasons, attempts = generate(
                model,
                r["query"],
                intent,
                facts,
                sources,
                lang
            )

            res["attempts"] = attempts

            if text == "NO_ANSWER":
                status = "no_answer"
                body_lines = [msg("no_data", lang)]
                tags = []

            elif text is None:
                status = "fallback"
                res["reasons"] = reasons
                body_lines = [msg("fallback_intro", lang)]
                tags = []

                for it in sources.items[:3]:
                    body_lines.append(
                        render_block(it["tag"], it["chunk"], 1200)
                    )
                    tags.append(it["tag"])

            else:
                status = "ok"
                body_lines = [text]
                tags = sorted(cited_tags(text))

                if intent == "compare":
                    body_lines.append(msg("compare_note", lang))

            parts = []

            if notes:
                parts.append("\n".join(notes))

            parts.append("\n".join(body_lines))

            if tags:
                parts.append(sources_footer(sources, tags, lang))

            return finish(
                res,
                "\n\n".join(parts),
                t0,
                status,
                lang,
                medical=True
            )

        if not body_lines:
            return finish(
                res,
                "\n".join(notes) or msg("no_data", lang),
                t0,
                "fixed",
                lang,
                medical=True
            )

        res["sources_text"] = sources.render()

        parts = []

        if notes:
            parts.append("\n".join(notes))

        parts.append("\n".join(body_lines))

        if tags:
            parts.append(sources_footer(sources, tags, lang))

        return finish(
            res,
            "\n\n".join(parts),
            t0,
            "verbatim",
            lang,
            medical=True
        )

    # ======================= أعراض =======================

    if not r["results"]:
        return finish(res, msg("no_data", lang), t0, "fixed", lang)

    for item in r["results"][:6]:
        sources.add(item["hit"]["chunk"], None, 380)

    facts = [
        "The user described a symptom, not a drug. List the OTC options in the sources whose labels "
        "mention it, one bullet per source. Do not recommend one over the others."
    ]

    res["sources_text"] = sources.render()

    text, reasons, attempts = generate(
        model,
        r["query"],
        "symptom_options",
        facts,
        sources,
        lang
    )

    res["attempts"] = attempts

    if text == "NO_ANSWER":
        status = "no_answer"
        body_lines = [msg("no_data", lang)]
        tags = []

    elif text is None:
        status = "fallback"
        res["reasons"] = reasons
        body_lines = [msg("fallback_intro", lang)]
        tags = []

        for it in sources.items[:4]:
            body_lines.append(
                render_block(it["tag"], it["chunk"], 500)
            )
            tags.append(it["tag"])

    else:
        status = "ok"
        body_lines = [text]
        tags = sorted(cited_tags(text))

    extras = []

    for item in r["results"][:6]:
        for h in item["extra"]:
            tag = sources.add(h["chunk"], None, 700)
            tags.append(tag)
            extras.append(render_block(tag, h["chunk"], 700))

    parts = ["\n".join(body_lines)]

    if extras:
        parts.append(
            msg("extra_intro", lang) + "\n" + "\n\n".join(extras)
        )

    if tags:
        parts.append(sources_footer(sources, tags, lang))

    return finish(
        res,
        "\n\n".join(parts),
        t0,
        status,
        lang,
        medical=True
    )
