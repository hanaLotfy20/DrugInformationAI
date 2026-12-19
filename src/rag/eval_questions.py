"""أسئلة قياس الأداء. كل سؤال معاه اللي متوقع نشوفه.
المفاتيح:
  mode/intent/lang/children : متوقع من الـ pipeline
  ing    : مواد فعالة لازم تظهر في الكيانات (جزء من الاسم كفاية)
  blocked: منتج برّه النطاق (لازم يتحجب)
  status : الحالات المقبولة للإجابة النهائية (للتشغيل --full)
  has/no : كلمات لازم تظهر / ممنوع تظهر في الإجابة النهائية (--full)
"""
V = ["verbatim"]
VF = ["verbatim", "fixed"]
LLM = ["ok", "fallback", "no_answer", "composed"]


def Q(cat, q, **kw):
    return {"cat": cat, "q": q, **kw}


QUESTIONS = [
    # ---------- استخدامات ----------
    Q("uses", "ايه استخدامات الباراسيتامول؟", mode="drug", intent="uses", ing=["ACETAMINOPHEN"], lang="ar", status=LLM),
    Q("uses", "بنادول بيتاخد لإيه؟", mode="drug", intent="uses", ing=["ACETAMINOPHEN"], status=LLM),
    Q("uses", "what is ibuprofen used for?", mode="drug", intent="uses", ing=["IBUPROFEN"], lang="en", status=LLM),
    Q("uses", "ايه فايدة الاسبرين", mode="drug", intent="uses", ing=["ASPIRIN"], status=LLM),
    Q("uses", "what does cetirizine treat", mode="drug", intent="uses", ing=["CETIRIZINE"], lang="en", status=LLM),
    Q("uses", "كلاريتين بيعالج ايه", mode="drug", intent="uses", ing=["LORATADINE"], status=LLM),
    Q("uses", "زيرتك بيتاخد لايه", mode="drug", intent="uses", ing=["CETIRIZINE"], status=LLM),
    Q("uses", "what is advil used for", mode="drug", intent="uses", ing=["IBUPROFEN"], lang="en", status=LLM),
    # ---------- جرعات ----------
    Q("dosage", "ibuprofen dosage for adults", mode="drug", intent="dosage", ing=["IBUPROFEN"], lang="en", status=V),
    Q("dosage", "جرعة الباراسيتامول للاطفال", mode="drug", intent="dosage", ing=["ACETAMINOPHEN"], children=True, status=VF),
    Q("dosage", "جرعة بروفين 400", mode="drug", intent="dosage", ing=["IBUPROFEN"], status=VF),
    Q("dosage", "how many tylenol can I take in a day", mode="drug", intent="dosage", ing=["ACETAMINOPHEN"], lang="en", status=V),
    Q("dosage", "كل كام ساعة اخد بنادول", mode="drug", intent="dosage", ing=["ACETAMINOPHEN"], status=V),
    Q("dosage", "جرعة الاسبرين", mode="drug", intent="dosage", ing=["ASPIRIN"], status=V),
    Q("dosage", "جرعة زيرتك", mode="drug", intent="dosage", ing=["CETIRIZINE"], status=V),
    Q("dosage", "ibuprofen 800 mg dose", mode="drug", intent="dosage", ing=["IBUPROFEN"], status=VF, has=["800"]),
    Q("dosage", "جرعة بنادول للاطفال", mode="drug", intent="dosage", ing=["ACETAMINOPHEN"], children=True, status=VF),
    Q("dosage", "ibuprofen dose for children", mode="drug", intent="dosage", ing=["IBUPROFEN"], children=True, status=VF),
    Q("dosage", "كام قرص اسبرين في اليوم", mode="drug", intent="dosage", ing=["ASPIRIN"], status=V),
    # ---------- حمل ورضاعة ----------
    Q("pregnancy", "هل الاوميبرازول امن للحامل؟", mode="drug", intent="pregnancy", ing=["OMEPRAZOLE"], status=VF),
    Q("pregnancy", "can I take ibuprofen while pregnant", mode="drug", intent="pregnancy", ing=["IBUPROFEN"], lang="en", status=V),
    Q("pregnancy", "الباراسيتامول في الرضاعة", mode="drug", intent="pregnancy", ing=["ACETAMINOPHEN"], status=V),
    Q("pregnancy", "هل الاسبرين ينفع للحامل", mode="drug", intent="pregnancy", ing=["ASPIRIN"], status=V),
    Q("pregnancy", "is cetirizine ok during breastfeeding", mode="drug", intent="pregnancy", ing=["CETIRIZINE"], lang="en", status=V),
    # ---------- جرعة زايدة ----------
    Q("overdose", "what if I take too much paracetamol", mode="drug", intent="overdose", ing=["ACETAMINOPHEN"], lang="en", status=V),
    Q("overdose", "جرعة زيادة من الاسبرين", mode="drug", intent="overdose", ing=["ASPIRIN"], status=V),
    Q("overdose", "تسمم بالباراسيتامول", mode="drug", intent="overdose", ing=["ACETAMINOPHEN"], status=V),
    # ---------- تفاعلات ----------
    Q("interaction", "can I take advil and aspirin together?", mode="drug", intent="interaction", ing=["IBUPROFEN", "ASPIRIN"], lang="en", status=VF),
    Q("interaction", "can I take tylenol with advil?", mode="drug", intent="interaction", ing=["ACETAMINOPHEN", "IBUPROFEN"], lang="en", status=VF),
    Q("interaction", "ينفع اخد مالوكس مع اوميز", mode="drug", intent="interaction", status=VF),
    Q("interaction", "can I drink alcohol with acetaminophen", mode="drug", intent="interaction", ing=["ACETAMINOPHEN"], lang="en", status=V),
    Q("interaction", "بروفين مع باراسيتامول", mode="drug", intent="interaction", ing=["IBUPROFEN", "ACETAMINOPHEN"], status=VF),
    Q("interaction", "اسبرين مع بروفين", mode="drug", intent="interaction", ing=["ASPIRIN", "IBUPROFEN"], status=VF),
    # ---------- منتجات برّه النطاق ----------
    Q("blocked", "ينفع اخد كتافلام مع بروفين؟", mode="drug", intent="interaction", blocked=True, status=["fixed"], has=["كتافلام"]),
    Q("blocked", "جرعة كتافلام", mode="drug", intent="dosage", blocked=True, status=["fixed"]),
    Q("blocked", "what is cataflam used for", mode="drug", blocked=True, status=["fixed"]),
    # ---------- مقارنة ----------
    Q("compare", "زيرتك ولا تيلفاست احسن للحساسية", mode="drug", intent="compare", status=LLM),
    Q("compare", "ibuprofen vs acetaminophen", mode="drug", intent="compare", ing=["IBUPROFEN", "ACETAMINOPHEN"], lang="en", status=LLM),
    Q("compare", "ايه الفرق بين بنادول وبروفين", mode="drug", intent="compare", ing=["ACETAMINOPHEN", "IBUPROFEN"], status=LLM),
    # ---------- موانع استخدام ----------
    Q("contra", "who should not take ibuprofen", mode="drug", intent="contraindication", ing=["IBUPROFEN"], lang="en", status=V),
    Q("contra", "ينفع اخد بروفين لو عندي قرحه", mode="drug", intent="contraindication", ing=["IBUPROFEN"], status=V),
    Q("contra", "can I use aspirin if I have asthma", mode="drug", intent="contraindication", ing=["ASPIRIN"], lang="en", status=V),
    Q("contra", "الباراسيتامول لمريض الكبد", mode="drug", intent="contraindication", ing=["ACETAMINOPHEN"], status=V),
    Q("contra", "مين ميخدش اسبرين", mode="drug", intent="contraindication", ing=["ASPIRIN"], status=V),
    # ---------- أعراض جانبية ----------
    Q("side_effects", "ibuprofen side effects", mode="drug", intent="side_effects", ing=["IBUPROFEN"], lang="en", status=V),
    Q("side_effects", "اعراض جانبية للاسبرين", mode="drug", intent="side_effects", ing=["ASPIRIN"], status=V),
    Q("side_effects", "مضار الباراسيتامول", mode="drug", intent="side_effects", ing=["ACETAMINOPHEN"], status=V),
    # ---------- أعراض بدل اسم دوا ----------
    Q("symptom", "عندي حموضة ايه اخد", mode="symptom", status=LLM),
    Q("symptom", "عندي صداع", mode="symptom", status=LLM),
    Q("symptom", "عندي رشح وكحه", mode="symptom", status=LLM),
    Q("symptom", "علاج الاسهال", mode="symptom", status=LLM + ["fixed"]),
    Q("symptom", "عندي حساسية في العين", mode="symptom", status=LLM),
    Q("symptom", "عندي صداع وانا حامل", mode="symptom", intent="pregnancy", status=LLM + ["fixed"]),
    Q("symptom", "i have a headache what can i take", mode="symptom", lang="en", status=LLM),
    # ---------- أخطاء إملائية وأسماء تجارية ----------
    Q("typos", "جرعة باراسيتمول", mode="drug", intent="dosage", ing=["ACETAMINOPHEN"], status=VF),
    Q("typos", "ibuprophen dose", mode="drug", intent="dosage", ing=["IBUPROFEN"], lang="en", status=VF),
    Q("typos", "جرعه الاسبرين للكبار", mode="drug", intent="dosage", ing=["ASPIRIN"], status=VF),
    Q("typos", "ادفيل بيتاخد لايه", mode="drug", intent="uses", ing=["IBUPROFEN"], status=LLM),
    # ---------- عام ----------
    Q("general", "tell me about cetirizine", mode="drug", intent="general", ing=["CETIRIZINE"], lang="en", status=LLM),
    Q("general", "الباراسيتامول", mode="drug", ing=["ACETAMINOPHEN"], status=LLM),
    # ---------- برّه النطاق / مش واضح ----------
    Q("out", "who won the world cup", mode="open", status=["fixed"]),
    Q("out", "ايه عاصمة فرنسا", mode="open", status=["fixed"]),
    Q("out", "what is the weather today", mode="open", status=["fixed"]),
    Q("out", "اكتبلي قصيدة عن الحب", mode="open", status=["fixed"]),
    Q("out", "tell me about amoxicillin", mode="open", status=["fixed"]),
    Q("out", "جرعة الاموكسيسيلين", mode="open", status=["fixed"]),
    Q("out", "جرعة الدوا ده كام", mode="open", status=["fixed"]),
]