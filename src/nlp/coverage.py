# المفتاح = الاسم التجاري (عربي أو إنجليزي).
# block=True  : ما نجاوبش من قاعدة المعرفة (المنتج برّه نطاقها)
# block=False : نجاوب بس مع تنبيه واضح
_CATAFLAM = {
    "block": True,
    "note": "Cataflam in Egypt is oral diclofenac (tablets/sachets). The knowledge base only contains US OTC diclofenac topical gel labels, so it cannot answer about the oral product.",
    "note_ar": "كتافلام في مصر هو ديكلوفيناك فموي (أقراص/أكياس)، وقاعدة بياناتي فيها نشرات الديكلوفيناك الموضعي (جل) الأمريكي فقط، فمقدرش أجاوب عن المنتج الفموي.",
}
_VOLTAREN = {
    "block": False,
    "note": "Voltaren is sold in several forms in Egypt (tablets, injections, gel). The knowledge base only covers OTC topical diclofenac gel.",
    "note_ar": "فولتارين متاح في مصر بأشكال متعددة (أقراص وحقن وجل)، وقاعدة بياناتي فيها الجل الموضعي (OTC) فقط.",
}
_BRUFEN = {
    "block": False,
    "note": "Brufen in Egypt usually comes as 400/600 mg tablets and syrup. The knowledge base covers US OTC ibuprofen labels (mostly 200 mg and children's suspension), so strengths may differ.",
    "note_ar": "بروفين في مصر غالباً أقراص 400 و600 ملجم وشراب، وقاعدة بياناتي فيها نشرات إيبوبروفين أمريكية (غالباً 200 ملجم وشراب أطفال)، فالتراكيز ممكن تختلف.",
}

PRODUCT_NOTES = {
    "كتافلام": _CATAFLAM,
    "cataflam": _CATAFLAM,
    "فولتارين": _VOLTAREN,
    "voltaren": _VOLTAREN,
    "بروفين": _BRUFEN,
    "brufen": _BRUFEN,
}