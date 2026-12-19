import re

from text_utils import normalize

# نية السؤال ← أنواع الـ chunks اللي نبحث فيها
INTENT_TYPES = {
    "overdose": ["overdosage", "keep_out_of_reach", "warnings"],
    "interaction": ["ask_doctor_pharmacist", "do_not_use", "warnings", "ask_doctor"],
    "pregnancy": ["pregnancy_breastfeeding"],
    "dosage": ["directions"],
    "contraindication": ["do_not_use", "ask_doctor", "stop_use"],
    "side_effects": ["stop_use", "when_using", "warnings"],
    "uses": ["uses"],
    "compare": ["uses", "identity"],
    "general": ["identity", "uses"],
}

OVERDOSE = re.compile(r"overdos|too much|toxic|poison|جرعه زياده|جرعه زايده|جرعه زائده|تسمم|سميه")
PREGNANCY = re.compile(r"pregnan|breast ?feed|nursing|lactat|حامل|حمل|رضاعه|ارضاع|مرضع|الحوامل")
COMPARE = re.compile(r"\bvs\b|versus|\bor\b|better|difference|احسن|افضل|ولا|الفرق|بدل")
INTERACTION = re.compile(
    r"interact|together|combin|mix|alcohol|at the same time|"
    r"مع بعض|تفاعل|يتعارض|تعارض|خلط|كحول|نفس الوقت|مع الاكل|مع القهوه")
DOSAGE = re.compile(
    r"\bdos(e|es|age)\b|how much|how many|how often|how long|"
    r"جرعه|جرعات|كام حبه|كام قرص|كام مره|كل كام|مرات في اليوم|كميه|مقدار|اخد كام")
CONTRA = re.compile(
    r"who should not|should not take|contraindic|avoid|not use|can i take|can i use|"
    r"is it ok|ulcer|hypertens|blood pressure|diabet|kidney|liver|asthma|glaucoma|prostate|"
    r"مين ميخدش|ممنوع|موانع|لا يجوز|يمنع|مينفعش|ينفع|قرحه|ضغط|سكر|كبد|ربو|بروستاتا|مياه زرقا")
SIDE = re.compile(
    r"side effect|adverse|warning|danger|risk|harm|safe|"
    r"اعراض جانبيه|اضرار|خطر|مضار|امن|مخاطر|تحذير")
USES = re.compile(
    r"\buse[sd]?\b|used for|what is|what does|treat|indicat|for what|"
    r"بيتاخد|بتاخد|لايه|استخدام|يستخدم|بيعالج|بتعالج|فايده|فوايد|فوائد|"
    r"بيعمل ايه|بتعمل ايه|ايه هو|ايه هي")
CHILDREN = re.compile(r"child|kid|infant|baby|toddler|اطفال|طفل|رضيع|عيال|ولاد|صغير")


def classify(text, n_drugs):
    t = " " + normalize(text) + " "
    children = bool(CHILDREN.search(t))
    if OVERDOSE.search(t):
        intent = "overdose"
    elif PREGNANCY.search(t):
        intent = "pregnancy"
    elif n_drugs >= 2:
        intent = "compare" if COMPARE.search(t) else "interaction"
    elif INTERACTION.search(t):
        intent = "interaction"
    elif DOSAGE.search(t):
        intent = "dosage"
    elif CONTRA.search(t):
        intent = "contraindication"
    elif SIDE.search(t):
        intent = "side_effects"
    elif USES.search(t):
        intent = "uses"
    else:
        intent = "general" if n_drugs else None
    return {"intent": intent, "children": children}