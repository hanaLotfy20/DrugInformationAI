import re

P = "Pain & Fever"
A = "Allergy"
C = "Cold, Cough & Flu"
G = "Gastrointestinal"
S = "Skin & Dermatology"
E = "Eye Care"
O = "Oral & Dental Care"

# أولوية الفئات لو المجموعة فيها مواد من فئات مختلفة ومفيش غرض واضح
PRIORITY = [C, A, P, G, S, E, O]

# كلمات في آخر الاسم نشيلها (أملاح)
TRAILING_SALTS = {
    "HYDROCHLORIDE", "DIHYDROCHLORIDE", "HCL", "HYDROBROMIDE", "SUCCINATE",
    "MALEATE", "TARTRATE", "BITARTRATE", "SULFATE", "MESYLATE", "FUMARATE",
    "PHOSPHATE", "MONOHYDRATE", "DIHYDRATE", "ANHYDROUS", "HYDRATE",
}

# توحيد أسماء بعد إزالة الأملاح
ALIASES = {
    "NAPROXEN SODIUM": "NAPROXEN",
    "DOCUSATE SODIUM": "DOCUSATE",
    "DOCUSATE CALCIUM": "DOCUSATE",
    "DICLOFENAC SODIUM": "DICLOFENAC",
    "DICLOFENAC DIETHYLAMINE": "DICLOFENAC",
    "OMEPRAZOLE MAGNESIUM": "OMEPRAZOLE",
    "ESOMEPRAZOLE MAGNESIUM": "ESOMEPRAZOLE",
    "HYDROCORTISONE ACETATE": "HYDROCORTISONE",
    "BACITRACIN ZINC": "BACITRACIN",
    "MICONAZOLE NITRATE": "MICONAZOLE",
    "CETYLPYRIDINIUM CHLORIDE": "CETYLPYRIDINIUM",
    "CARBOXYMETHYLCELLULOSE SODIUM": "CARBOXYMETHYLCELLULOSE",
    "LEVOMENTHOL": "MENTHOL",
    "PSYLLIUM HUSK": "PSYLLIUM",
    "SENNOSIDES A AND B": "SENNOSIDES",
    "DIPHENHYDRAMINE CITRATE": "DIPHENHYDRAMINE",
    "FLUTICASONE PROPIONATE": "FLUTICASONE",
    "FLUTICASONE FUROATE": "FLUTICASONE",
    "CROMOLYN SODIUM": "CROMOLYN",
    "TRIAMCINOLONE ACETONIDE": "TRIAMCINOLONE",
    "CAMPHOR OIL": "CAMPHOR",
    "WHITE PETROLATUM": "PETROLATUM",
    "ANHYDROUS CITRIC ACID": "CITRIC ACID",
}

# مواد أساسية: الاسم -> الفئات الممكنة (أول فئة هي الافتراضية)
CORE = {
    # Pain & Fever
    "ACETAMINOPHEN": (P,), "IBUPROFEN": (P,), "ASPIRIN": (P,),
    "NAPROXEN": (P,), "DICLOFENAC": (P,), "MAGNESIUM SALICYLATE": (P,),
    "TROLAMINE SALICYLATE": (P,), "CAPSAICIN": (P,),
    "CAPSICUM OLEORESIN": (P,), "PAMABROM": (P,),
    "METHYL SALICYLATE": (P, O), "MENTHOL": (P, C, O, S),
    "CAMPHOR": (P, C, S), "EUCALYPTUS OIL": (C, P),
    "LIDOCAINE": (P, S, O), "BENZOCAINE": (O, S, C),
    # Allergy
    "CETIRIZINE": (A,), "LORATADINE": (A,), "FEXOFENADINE": (A,),
    "LEVOCETIRIZINE": (A,), "CLEMASTINE": (A,), "AZELASTINE": (A,),
    "FLUTICASONE": (A,), "TRIAMCINOLONE": (A,), "BUDESONIDE": (A,),
    "CROMOLYN": (A,), "CHLORPHENIRAMINE": (A, C),
    "BROMPHENIRAMINE": (A, C), "DEXBROMPHENIRAMINE": (A, C),
    "TRIPROLIDINE": (A, C), "PYRILAMINE": (A, P),
    "DIPHENHYDRAMINE": (A, S, P),
    # Cold, Cough & Flu
    "DEXTROMETHORPHAN": (C,), "GUAIFENESIN": (C,),
    "PSEUDOEPHEDRINE": (C, A), "PHENYLEPHRINE": (C, E),
    "DOXYLAMINE": (C,), "OXYMETAZOLINE": (C, E), "CODEINE": (C,),
    "PHENOL": (C, S, O), "DYCLONINE": (C, O),
    # Gastrointestinal
    "FAMOTIDINE": (G,), "OMEPRAZOLE": (G,), "ESOMEPRAZOLE": (G,),
    "LANSOPRAZOLE": (G,), "CIMETIDINE": (G,), "CALCIUM CARBONATE": (G,),
    "MAGNESIUM HYDROXIDE": (G,), "ALUMINUM HYDROXIDE": (G,),
    "MAGNESIUM CARBONATE": (G,),
    "SODIUM BICARBONATE": (G, S), "LOPERAMIDE": (G,),
    "BISMUTH SUBSALICYLATE": (G,), "SIMETHICONE": (G,), "BISACODYL": (G,),
    "DOCUSATE": (G,), "SENNOSIDES": (G,), "POLYETHYLENE GLYCOL 3350": (G,),
    "PSYLLIUM": (G,), "METHYLCELLULOSE": (G,), "MECLIZINE": (G,),
    "DIMENHYDRINATE": (G,),
    # Skin & Dermatology
    "HYDROCORTISONE": (S,), "CLOTRIMAZOLE": (S,), "TERBINAFINE": (S,),
    "MICONAZOLE": (S,), "TOLNAFTATE": (S,), "BUTENAFINE": (S,),
    "KETOCONAZOLE": (S,), "BENZOYL PEROXIDE": (S,), "SALICYLIC ACID": (S,),
    "ADAPALENE": (S,), "SELENIUM SULFIDE": (S,), "PYRITHIONE ZINC": (S,),
    "COAL TAR": (S,), "BACITRACIN": (S,), "NEOMYCIN": (S,),
    "POLYMYXIN B": (S,), "PRAMOXINE": (S,), "POVIDONE IODINE": (S,),
    "PERMETHRIN": (S,), "MINOXIDIL": (S,), "CALAMINE": (S,),
    "UNDECYLENIC ACID": (S,), "RESORCINOL": (S,), "WITCH HAZEL": (S,),
    "HYDROGEN PEROXIDE": (S, O),
    # Eye Care
    "TETRAHYDROZOLINE": (E,), "NAPHAZOLINE": (E,), "PHENIRAMINE": (E, A),
    "CARBOXYMETHYLCELLULOSE": (E,), "HYPROMELLOSE": (E,),
    "POLYVINYL ALCOHOL": (E,), "POLYETHYLENE GLYCOL 400": (E,),
    "DEXTRAN 70": (E,), "KETOTIFEN": (E, A), "OLOPATADINE": (E, A),
    # Oral & Dental Care
    "SODIUM FLUORIDE": (O,), "STANNOUS FLUORIDE": (O,),
    "SODIUM MONOFLUOROPHOSPHATE": (O,), "CETYLPYRIDINIUM": (O,),
    "POTASSIUM NITRATE": (O,), "THYMOL": (O,), "EUCALYPTOL": (O,),
    "CARBAMIDE PEROXIDE": (O,),
}

# مواد مساعدة: مسموح تكون موجودة مع مادة أساسية، بس لوحدها مش بتخلي المنتج داخل النطاق
AUX = {
    "CAFFEINE", "GLYCERIN", "PETROLATUM", "SILICON DIOXIDE", "ZINC OXIDE",
    "ZINC ACETATE", "ALCOHOL", "ISOPROPYL ALCOHOL", "SODIUM CHLORIDE",
    "MINERAL OIL", "PANTHENOL", "SULFUR", "BENZALKONIUM CHLORIDE",
    "BENZETHONIUM CHLORIDE", "POVIDONE", "PROPYLENE GLYCOL", "DIMETHICONE",
    "FERRIC OXIDE RED", "ALLANTOIN", "WATER", "CITRIC ACID", "BENZYL ALCOHOL",
}

HEADER_WORDS = {"purpose", "purposes", "use", "uses", "active ingredient",
                "active ingredients", "drug facts"}

# منتجات برّه الفئات الـ 7 (جنسية / مهبلية): نستبعدها
OUT_OF_SCOPE_PURPOSE = re.compile(
    r"desensitiz|vagin|spermicid|contracept|male genital |dialysis", re.I
)

# كلمات الغرض -> الفئة (الترتيب مهم: الأول يبقى الفئة الأساسية)
PURPOSE_RULES = [
    (S, r"hemorrhoid|anorectal|rectal"),
    (C, r"cough|expectorant|decongestant|\bcold\b(?! sore)|\bflu\b|sore throat|nasal"),
    (A, r"antihistamine|allerg"),
    (G, r"antacid|acid reducer|heartburn|laxative|stool softener|antigas|"
        r"anti-gas|\bgas\b|diarrhea|antiemetic|nausea|motion sickness|constipation|"
        r"dyspepsia|indigestion|upset stomach"),
    (E, r"\beyes?\b|ophthalmic|redness reliever|lubricant|\btears?\b"),
    (O, r"anticavity|cavit|gingivitis|plaque|tooth|teeth|mouth|\boral\b|\bgum|dental"),
    (S, r"acne|antifungal|anti.?itch|antipruritic|wart|dandruff|first aid|"
        r"antiseptic|hair|skin|rash|psoria|eczema|ringworm|athlete|itch|burn"),
    (P, r"pain|fever|analgesic|arthritis|muscle|ache"),
]


def canon(name):
    n = name.upper()
    n = re.sub(r"\(.*?\)", " ", n)
    n = n.split(",")[0]
    n = re.sub(r"[^A-Z0-9 ]+", " ", n)
    tokens = n.split()
    while len(tokens) > 1 and tokens[-1] in TRAILING_SALTS:
        tokens.pop()
    n = " ".join(tokens)
    return ALIASES.get(n, n)


def purpose_text(rec):
    """نص الغرض بعد تجاهل العناوين، ولو فاضي نستخدم أول جزء من الـ Uses."""
    lines = []
    for line in (rec.get("purpose") or "").split("\n"):
        key = re.sub(r"[^a-z ]", "", line.lower()).strip()
        if key and key not in HEADER_WORDS and not key.startswith("active ingredient"):
            lines.append(line.strip())
    text = " ".join(lines)
    if not text:
        text = (rec.get("uses") or "")[:300]
    return text.lower()


def purpose_categories(text):
    """كل الفئات اللي الغرض بيطابقها، بالترتيب ومن غير تكرار."""
    cats = []
    for cat, pattern in PURPOSE_RULES:
        if cat not in cats and re.search(pattern, text):
            cats.append(cat)
    return cats