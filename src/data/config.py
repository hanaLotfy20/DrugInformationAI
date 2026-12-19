BASE_URL = "https://dailymed.nlm.nih.gov/dailymed/services/v2"
OTC_DOCTYPE = "34390-5"

# الاسم هنا = كلمة البحث في عنوان الـ label (غالباً المادة الفعالة).
# توزيع الفئات النهائي هنعمله بعدين من محتوى الـ label نفسه، فالفئة هنا للتنظيم بس.
CATEGORIES = {
    "Pain & Fever": [
        "acetaminophen", "ibuprofen", "aspirin", "naproxen",
        "diclofenac", "lidocaine", "menthol", "methyl salicylate",
        "capsaicin", "magnesium salicylate", "trolamine salicylate",
    ],
    "Allergy": [
        "cetirizine", "loratadine", "fexofenadine", "diphenhydramine",
        "chlorpheniramine", "levocetirizine", "brompheniramine",
        "clemastine", "triprolidine", "azelastine", "fluticasone",
        "triamcinolone", "budesonide", "cromolyn",
    ],
    "Cold, Cough & Flu": [
        "dextromethorphan", "guaifenesin", "pseudoephedrine",
        "phenylephrine", "doxylamine", "oxymetazoline", "camphor",
        "phenol", "dyclonine",
    ],
    "Gastrointestinal": [
        "famotidine", "omeprazole", "esomeprazole", "lansoprazole",
        "cimetidine", "calcium carbonate", "magnesium hydroxide",
        "aluminum hydroxide", "sodium bicarbonate", "alginic acid",
        "loperamide", "bismuth subsalicylate", "simethicone",
        "bisacodyl", "docusate", "sennosides", "polyethylene glycol",
        "psyllium", "methylcellulose", "meclizine", "dimenhydrinate",
    ],
    "Skin & Dermatology": [
        "hydrocortisone", "clotrimazole", "terbinafine", "miconazole",
        "tolnaftate", "butenafine", "ketoconazole", "benzoyl peroxide",
        "salicylic acid", "adapalene", "selenium sulfide",
        "pyrithione zinc", "coal tar", "bacitracin", "neomycin",
        "polymyxin", "pramoxine", "povidone-iodine", "permethrin",
        "minoxidil", "calamine",
    ],
    "Eye Care": [
        "tetrahydrozoline", "naphazoline", "pheniramine",
        "carboxymethylcellulose", "hypromellose", "polyvinyl alcohol",
        "polyethylene glycol 400", "propylene glycol", "dextran 70",
        "povidone", "ketotifen", "olopatadine",
    ],
    "Oral & Dental Care": [
        "sodium fluoride", "stannous fluoride", "sodium monofluorophosphate",
        "benzocaine", "cetylpyridinium", "potassium nitrate",
        "thymol", "eucalyptol", "carbamide peroxide",
    ],
}