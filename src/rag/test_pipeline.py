from pipeline import Pipeline

QUERIES = [
    "ibuprofen dose for children",
    "ibuprofen dosage for adults",
    "جرعة الباراسيتامول للاطفال",
    "جرعة الباراسيتامول للكبار",
    "جرعة بروفين 400",
    "جرعة كتافلام",
    "can I take tylenol with advil?",
    "can I take advil and aspirin together?",
    "ينفع اخد كتافلام مع بروفين؟",
    "وجع ضرس",
    "عندي حموضة ايه اخد",
    "علاج الاسهال",
    "عندي صداع وانا حامل",
    "ايه استخدامات الباراسيتامول؟",
    "بنادول بيتاخد لإيه؟",
    "هل ممكن اخده once a day؟",
    "who won the world cup",
]


def show(h, label="", body_len=90):
    c = h["chunk"]
    head = c["text"].split("\n", 1)[0][:70]
    body = c["text"].split("\n", 1)[-1][:body_len].replace("\n", " ")
    print(f"     {label}{h['score']:.2f} | {c['type']:22} | {head}")
    print(f"            {body}")


p = Pipeline()
for q in QUERIES:
    r = p.run(q)
    ents = ", ".join(
        f"{e['surface']}->{'+'.join(e['ingredients'])}" + (" (fuzzy)" if e["fuzzy"] else "")
        for e in r["entities"]) or "-"
    print("\n" + "=" * 92)
    print(f"Q: {q}")
    print(f"   lang={r['language']} | intent={r['intent']} | children={r['children']} | "
          f"adults={r['adults']} | mode={r['mode']} | symptoms={r['symptoms'] or '-'}")
    print(f"   drugs: {ents}")
    if r["mode"] == "drug":
        for res in r["results"]:
            print(f"   [{'+'.join(res['entity']['ingredients'])}] match={res['match']}")
            if res["blocked"]:
                print("     BLOCKED:", res["note"])
                continue
            if res["note"]:
                print("     NOTE:", res["note"])
            if res["audience_note"]:
                print("     AUDIENCE:", res["audience_note"])
            if res["strength_mismatch"]:
                print("     STRENGTH NOT IN DATA. available:", "; ".join(res["available_strengths"][:5]))
            if res["mentions_other"] is not None:
                print("     label mentions the other drug/class:", res["mentions_other"])
            for h in res["mention_hits"]:
                show(h, "MENTION ")
            for h in res["hits"]:
                show(h)
        for combo in r["combo_products"]:
            show({"score": 0.0, "chunk": combo["chunk"]}, f"COMBO({combo['match']}) ", body_len=120)
    elif r["mode"] == "symptom":
        for item in r["results"]:
            print(f"   option: {item['ingredient']}")
            show(item["hit"], body_len=70)
            for h in item["extra"]:
                show(h, "EXTRA   ", body_len=70)
    else:
        print(f"   out_of_scope={r['out_of_scope']} | needs_clarification={r['needs_clarification']}")
        for h in r["results"][:1]:
            show(h, body_len=70)