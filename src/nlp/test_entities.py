from entities import DrugLexicon
from text_utils import detect_language

lex = DrugLexicon()
lex.report()

QUERIES = [
    "what is paracetamol used for?",
    "can I take tylenol with advil?",
    "ibuprofin dosage for adults",
    "side effects of Benadryl",
    "is claritin safe in pregnancy",
    "can I drink alcohol with acetaminophen",
    "heartburn medicine",
    "ايه استخدامات الباراسيتامول؟",
    "بنادول بيتاخد لإيه؟",
    "ينفع اخد كتافلام مع بروفين؟",
    "جرعة الكلاريتين للكبار",
    "الايبوبروفين ينفع مع قرحة المعدة؟",
    "هل الاوميبرازول امن للحامل؟",
    "زيرتك ولا تيلفاست احسن للحساسية",
    "علاج الاسهال",
    "عندي صداع ايه اخد",
    "اخد ديفينهيدرامين للنوم",
    "الباراسيتامول للاطفال",
    "اسبيرين للقلب",
    "جرعة paracetamol للاطفال",
    "ينفع اخد مالوكس مع اوميز",
    "what is dayquil",
    "is excedrin safe",
]

print()
for q in QUERIES:
    ents = lex.extract(q)
    shown = ", ".join(
        f"{e['surface']} -> {' + '.join(e['ingredients'])} [{e['source']}"
        + (f", FUZZY {e['score']}" if e["fuzzy"] else "") + "]"
        for e in ents
    ) or "(no drug found)"
    print(f"[{detect_language(q)}] {q}\n      {shown}")