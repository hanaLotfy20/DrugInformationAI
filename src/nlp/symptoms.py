from text_utils import arabic_variants, normalize

SYMPTOMS = [
    {"id": "headache", "en": ["headache", "headaches", "migraine"], "ar": ["صداع", "صداع نصفي"],
     "ingredients": ["ACETAMINOPHEN", "IBUPROFEN", "ASPIRIN", "NAPROXEN"]},
    {"id": "fever", "en": ["fever", "high temperature"], "ar": ["سخونيه", "حراره", "حمي"],
     "ingredients": ["ACETAMINOPHEN", "IBUPROFEN"]},
    {"id": "body_pain", "en": ["pain", "ache", "aches", "backache", "muscle pain", "joint pain", "arthritis"],
     "ar": ["الم", "وجع", "وجع عضلات", "الم الظهر", "وجع الظهر", "مفاصل"],
     "ingredients": ["ACETAMINOPHEN", "IBUPROFEN", "NAPROXEN", "ASPIRIN", "DICLOFENAC",
                     "METHYL SALICYLATE", "MENTHOL", "CAPSAICIN"]},
    {"id": "toothache", "en": ["toothache", "tooth pain", "dental pain"],
     "ar": ["وجع ضرس", "وجع الضرس", "الم اسنان", "وجع اسنان", "وجع الاسنان"],
     "ingredients": ["BENZOCAINE", "ACETAMINOPHEN", "IBUPROFEN"]},
    {"id": "menstrual", "en": ["menstrual cramps", "period pain", "cramps"],
     "ar": ["الم الدوره", "مغص الدوره", "تقلصات الدوره"],
     "ingredients": ["IBUPROFEN", "NAPROXEN", "ACETAMINOPHEN", "PAMABROM"]},
    {"id": "allergy", "en": ["allergy", "allergies", "hay fever", "sneezing", "runny nose"],
     "ar": ["حساسيه", "عطس", "حساسيه الانف"],
     "ingredients": ["CETIRIZINE", "LORATADINE", "FEXOFENADINE", "DIPHENHYDRAMINE", "CHLORPHENIRAMINE"]},
    {"id": "cough", "en": ["cough", "coughing"], "ar": ["كحه", "سعال"],
     "ingredients": ["DEXTROMETHORPHAN", "GUAIFENESIN"]},
    {"id": "cold_flu", "en": ["cold", "flu", "influenza"], "ar": ["برد", "نزله برد", "انفلونزا", "رشح", "زكام"],
     "ingredients": ["ACETAMINOPHEN", "DEXTROMETHORPHAN", "GUAIFENESIN", "PSEUDOEPHEDRINE", "PHENYLEPHRINE"]},
    {"id": "congestion", "en": ["congestion", "stuffy nose", "blocked nose", "nasal congestion", "sinus"],
     "ar": ["احتقان", "انسداد الانف", "انف مسدود"],
     "ingredients": ["PSEUDOEPHEDRINE", "PHENYLEPHRINE", "OXYMETAZOLINE"]},
    {"id": "sore_throat", "en": ["sore throat", "throat pain"],
     "ar": ["التهاب الحلق", "وجع الزور", "الم الحلق", "وجع الحلق", "التهاب اللوز"],
     "ingredients": ["PHENOL", "BENZOCAINE", "DYCLONINE", "MENTHOL"]},
    {"id": "heartburn", "en": ["heartburn", "acid reflux", "acidity", "indigestion", "sour stomach"],
     "ar": ["حموضه", "حرقان", "حرقان المعده", "ارتجاع", "عسر هضم"],
     "ingredients": ["FAMOTIDINE", "CALCIUM CARBONATE", "OMEPRAZOLE", "ALUMINUM HYDROXIDE",
                     "MAGNESIUM HYDROXIDE", "SODIUM BICARBONATE"]},
    {"id": "gas", "en": ["gas", "bloating", "bloated"], "ar": ["غازات", "انتفاخ", "غاز"],
     "ingredients": ["SIMETHICONE"]},
    {"id": "diarrhea", "en": ["diarrhea", "loose stools"], "ar": ["اسهال"],
     "ingredients": ["LOPERAMIDE", "BISMUTH SUBSALICYLATE"]},
    {"id": "constipation", "en": ["constipation", "constipated"], "ar": ["امساك"],
     "ingredients": ["BISACODYL", "SENNOSIDES", "DOCUSATE", "POLYETHYLENE GLYCOL 3350", "PSYLLIUM"]},
    {"id": "nausea", "en": ["nausea", "motion sickness", "vomiting", "travel sickness"],
     "ar": ["غثيان", "دوار السفر", "دوخه السفر", "ترجيع", "قيء"],
     "ingredients": ["MECLIZINE", "DIMENHYDRINATE"]},
    {"id": "acne", "en": ["acne", "pimples", "blackheads"], "ar": ["حب شباب", "حبوب الوجه", "بثور"],
     "ingredients": ["SALICYLIC ACID", "BENZOYL PEROXIDE", "ADAPALENE"]},
    {"id": "dandruff", "en": ["dandruff"], "ar": ["قشره", "قشره الراس"],
     "ingredients": ["PYRITHIONE ZINC", "SELENIUM SULFIDE", "COAL TAR", "KETOCONAZOLE", "SALICYLIC ACID"]},
    {"id": "fungal", "en": ["fungal", "athlete's foot", "athletes foot", "ringworm", "jock itch"],
     "ar": ["فطريات", "قدم الرياضي", "سعفه", "فطر"],
     "ingredients": ["CLOTRIMAZOLE", "MICONAZOLE", "TERBINAFINE", "TOLNAFTATE", "BUTENAFINE"]},
    {"id": "itch_rash", "en": ["itch", "itching", "rash", "insect bite", "bug bite", "eczema"],
     "ar": ["هرش", "حكه", "طفح", "لسعه", "لدغه", "اكزيما"],
     "ingredients": ["HYDROCORTISONE", "DIPHENHYDRAMINE", "PRAMOXINE"]},
    {"id": "wart", "en": ["wart", "warts", "callus", "corn"], "ar": ["ثؤلول", "ثاليل", "مسمار القدم", "مسامير"],
     "ingredients": ["SALICYLIC ACID"]},
    {"id": "wound", "en": ["wound", "scrape", "minor burn", "cut"], "ar": ["جرح", "جروح", "خدش", "حرق بسيط"],
     "ingredients": ["BACITRACIN", "POVIDONE IODINE", "NEOMYCIN"]},
    {"id": "hair_loss", "en": ["hair loss", "baldness", "hair thinning"], "ar": ["تساقط الشعر", "صلع", "الشعر بيقع"],
     "ingredients": ["MINOXIDIL"]},
    {"id": "dry_eye", "en": ["dry eye", "dry eyes"], "ar": ["جفاف العين", "عين جافه"],
     "ingredients": ["CARBOXYMETHYLCELLULOSE", "POLYVINYL ALCOHOL", "HYPROMELLOSE",
                     "POLYETHYLENE GLYCOL 400", "DEXTRAN 70"]},
    {"id": "red_eye", "en": ["red eye", "red eyes", "eye redness"], "ar": ["احمرار العين", "عين حمرا"],
     "ingredients": ["TETRAHYDROZOLINE", "NAPHAZOLINE"]},
    {"id": "eye_allergy", "en": ["itchy eyes", "eye allergy"], "ar": ["حساسيه العين", "هرش العين"],
     "ingredients": ["KETOTIFEN", "OLOPATADINE"]},
    {"id": "cavities", "en": ["cavities", "tooth decay"], "ar": ["تسوس", "تسوس الاسنان"],
     "ingredients": ["SODIUM FLUORIDE", "STANNOUS FLUORIDE", "SODIUM MONOFLUOROPHOSPHATE"]},
    {"id": "sensitive_teeth", "en": ["sensitive teeth", "tooth sensitivity"], "ar": ["حساسيه الاسنان"],
     "ingredients": ["POTASSIUM NITRATE"]},
    {"id": "gums_breath", "en": ["gingivitis", "bad breath", "gum disease"],
     "ar": ["التهاب اللثه", "رائحه الفم", "لثه"],
     "ingredients": ["CETYLPYRIDINIUM", "EUCALYPTOL", "THYMOL", "STANNOUS FLUORIDE"]},
    {"id": "insomnia", "en": ["insomnia", "sleeplessness", "trouble sleeping"],
     "ar": ["ارق", "صعوبه النوم", "قله النوم"],
     "ingredients": ["DIPHENHYDRAMINE", "DOXYLAMINE"]},
]


def _haystack(text):
    t = normalize(text)
    variants = set()
    for tok in t.split():
        variants.update(arabic_variants(tok))
    return " " + t + " ", variants


def find_symptoms(text):
    padded, variants = _haystack(text)
    hits = []   # (العرض, الكلمة اللي طابقت)
    for s in SYMPTOMS:
        for kw in s["en"] + s["ar"]:
            k = normalize(kw)
            ok = (" " + k + " ") in padded if " " in k else k in variants
            if ok:
                hits.append((s, k))
                break
    # نشيل العرض العام لو كلمته جزء من كلمة عرض أدق (وجع ⊂ وجع ضرس)
    keep = []
    for s, k in hits:
        contained = any(k != k2 and (" " + k + " ") in (" " + k2 + " ") for _, k2 in hits)
        if not contained:
            keep.append(s)
    return keep