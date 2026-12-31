"""Made-up cards, bills and spends, to look around without connecting anything. Nothing here can be paid."""
import datetime as dt, random

CARDS = [  # name, issuer, made-up last 4, days until due, spends on the bill, spends since
    ("HDFC Regalia Gold", "hdfc", "5012", 6,
     [("MakeMyTrip", 11846), ("Zomato", 640), ("Lifestyle", 3299), ("Starbucks", 715), ("Reliance Digital", 7490), ("Zomato", 385), ("Netflix", 649)], [("Zomato", 520), ("Starbucks", 410), ("Uber", 286)]),
    ("Axis Ace", "axis", "5924", 11,
     [("Airtel", 1178), ("Zepto", 1267), ("Swiggy", 486), ("Tata Play", 599), ("Zepto", 743.5), ("Swiggy", 312), ("Apollo Pharmacy", 890), ("Ola", 254), ("Swiggy", 654)], [("Zepto", 962), ("Swiggy", 427), ("Ola", 198)]),
    ("Amazon Pay ICICI", "icici", "4100", 14,
     [("Amazon", 1349), ("Amazon Grocery", 1826), ("Amazon", 599), ("Lenskart", 2400), ("Amazon", 349), ("BookMyShow", 760)], [("Amazon", 879), ("Amazon Grocery", 942)]),
    ("IDFC FIRST Select", "idfc", "7749", 17, [("Croma", 8990), ("IRCTC", 1640), ("Decathlon", 2697), ("Domino's", 575)], [("IRCTC", 845)]),
    ("HDFC Millennia", "hdfc", "6836", -5, [("BigBasket", 2318), ("Myntra", 2196), ("Nykaa", 1140), ("BigBasket", 1743)], [("BigBasket", 1287), ("Myntra", 999)]),
]


def fill(s):
    """Six months for every card, each bill opening with the payment of the one before."""
    R = random.Random(27)
    day = lambda n: (dt.date.today() + dt.timedelta(n)).isoformat()
    for product, issuer, last4, due, inside, since in CARDS:
        c = s.add_card(issuer, product, last4, vpa="" if issuer == "hdfc" else f"card.{last4}@example")
        s.db.execute("update cards set product=?, verified_at=? where id=?", (product, day(-30), c))
        before = None
        for m in range(5, -1, -1):
            lines = [(n, max(90, round(a * R.uniform(.55, 1.35)))) for n, a in R.sample(inside, max(1, len(inside) - R.randint(0, 2)))] if m else inside
            total, made = round(sum(a for _, a in lines) * 100), due - 19 - 30 * m
            sid = s.add_statement(c, total, day(due - 30 * m), max(20000, total // 20), day(made))
            for i, (n, a) in enumerate(lines):
                s.add_transaction(c, day(made - 1 - i * 27 // len(lines)), n, round(a * 100), sid)
            if before:
                s.db.execute("update statements set previous=? where id=?", (before, sid))
                s.db.execute("insert into transactions(card_id,statement_id,day,merchant,amount,kind) values(?,?,?,'Payment',?,'payment')", (c, sid, day(made - 13), before))
            before = total
        for i, (n, a) in enumerate(since):
            s.add_transaction(c, day(-i * 2 - (i > 0)), n, round(a * 100))
        if due < 0:
            s.db.execute("insert into payments(card_id,statement_id,kind,amount,vpa,at,status) values(?,?,'bill',?,?,?,'paid')", (c, sid, total, f"card.{last4}@example", day(min(due, 0) - 4) + "T21:10:00"))
