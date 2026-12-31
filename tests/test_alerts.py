import datetime as dt, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "carddocket"))
import alerts
from store import Store

SAMPLES = [
    ("hdfc", "We would like to inform you that Rs. 1,234.50 has been debited from your HDFC Bank Credit Card ending 1111 towards EXAMPLE CAFE on 05 Dec, 2026 at 10:11:12 . To check your available balance", ("spend", "1111", 123450, "2026-12-05", "EXAMPLE CAFE")),
    ("hdfc", "Rs.45.00 is debited from your HDFC Bank RuPay Credit Card XX1111 to shop@upi EXAMPLE SHOP on 05-12-26. UPI transaction reference", ("spend", "1111", 4500, "2026-12-05", "shop@upi EXAMPLE SHOP")),
    ("hdfc", "Transaction Details: Rs.45.00 has been debited from your RuPay Credit Card (ending 1111) Paid to: shop@upi Date: 05-12-26 UPI Transaction Reference Number: 1", ("spend", "1111", 4500, "2026-12-05", "shop@upi")),
    ("icici", "Your ICICI Bank Credit Card XX1111 has been used for a transaction of INR 2,000.00 on Dec 05, 2026 at 01:02:03. Info: EXAMPLE STORE. The Available Credit Limit on your card is INR 98,000.00 and Total", ("spend", "1111", 200000, "2026-12-05", "EXAMPLE STORE")),
    ("icici", "Payment of INR 5 on your ICICI Bank Credit Card XX1111 was received by us on December 05, 2026. Thank you.", ("payment", "1111", 500, "2026-12-05", "Payment received")),
    ("idfc", "Dear Cardmember, INR 99.00 was spent on your IDFC FIRST Bank Credit Card ending XX1111 at EXAMPLE on 05 DEC 2026 at 10:11 AM Available Limit: INR 100000", ("spend", "1111", 9900, "2026-12-05", "EXAMPLE")),
    ("idfc", "Payment of Rs. 1,000.00 has been received on your FIRST Wealth Credit Card ending with XX1111 on 05 Dec 2026. Do not share", ("payment", "1111", 100000, "2026-12-05", "Payment received")),
]


class T(unittest.TestCase):
    def test_layouts(self):
        for issuer, text, want in SAMPLES:
            r = alerts.read(issuer, text)
            self.assertIsInstance(r, dict, text)
            self.assertEqual((r["kind"], r["last4"], r["amount"], r["day"], r["merchant"]), want)

    def test_never_guesses(self):
        self.assertEqual(alerts.read("hdfc", "Rs.45.00 is debited from your account 1111 to x on 05-12-26"), "skip")
        self.assertEqual("foreign", alerts.read("icici", "Credit Card XX1111 has been used for a transaction of USD 20.00 on Dec 05, 2026 at 01:02:03. Info: X. The Available Credit Limit"))
        self.assertIsNone(alerts.read("axis", SAMPLES[0][1]))
        self.assertIsNone(alerts.read("icici", "Pay INR 500 today"))

    def test_once_and_new_card_cannot_be_paid(self):
        with tempfile.TemporaryDirectory() as d:
            s = Store(d + "/t.db")
            for i, (issuer, text, _) in enumerate(SAMPLES):
                self.assertTrue(s.add_alert(f"m{i}", issuer, alerts.read(issuer, text)))
                self.assertFalse(s.add_alert(f"m{i}", issuer, alerts.read(issuer, text)))
            self.assertTrue(s.add_alert("z", "icici", None))
            self.assertFalse(s.add_alert("z", "icici", None))
            self.assertTrue(s.add_alert("z", "icici", "foreign"))
            self.assertFalse(s.add_alert("z", "icici", alerts.read(*SAMPLES[2][:2])))
            cards = s.state()["cards"]
            self.assertEqual(len(cards), 3)
            for c in cards:
                self.assertEqual(c["vpa"], "")
                with self.assertRaises(ValueError):
                    s.start(c["id"], 100)
            ic = next(c for c in cards if c["issuer"] == "icici")
            self.assertEqual((len(ic["since"]), [r["amount"] for r in ic["received"]]), (1, [500]))
            s.set_vpa(ic["id"], mobile="9812345678")
            s.set_statement(ic["id"], 5000, "2027-01-05")
            self.assertEqual(s.start(ic["id"], 100)["vpa"], "ccpay.98123456781111@icici")
            s.db.close()


    def test_statement_replaces_alerts_and_cards_never_mix(self):
        with tempfile.TemporaryDirectory() as d:
            s = Store(d + "/t.db")
            s.add_alert("a", "hdfc", dict(kind="spend", last4="1111", amount=100, day="2026-12-01", merchant="X"))
            s.add_alert("b", "hdfc", dict(kind="spend", last4="1111", amount=700, day="2026-12-20", merchant="Y"))
            bill = dict(issuer="hdfc", last4="1111", day="2026-12-16", due="2027-01-05", total=600, minimum=100, previous=1000, rounded=0, ok=True,
                        lines=[("2026-12-01", "X", 650), ("2026-12-02", "ODD NAME", -1000), ("2026-12-03", "Refund", -50)])
            for _ in range(2):                                  # reading the same bill again changes nothing
                s.add_parsed("m2", "HDFC Millennia", bill)
            c, = s.state()["cards"]
            self.assertEqual((c["label"], c["last4"], c["gap"], c["statement"]["left"], len(c["inside"])), ("HDFC Millennia", "1111", 0, 600, 2))
            self.assertEqual([t["merchant"] for t in c["since"]], ["Y"])
            s.add_alert("p", "hdfc", dict(kind="payment", last4="1111", amount=600, day="2026-12-22", merchant="Payment received"))
            self.assertEqual(s.state()["cards"][0]["statement"]["left"], 0)
            s.add_parsed("m3", "HDFC Millennia", dict(bill, last4="3333", day="2027-01-16"))      # same bank, same name, another number: another card
            self.assertEqual(sorted((c["last4"], len(c["bills"])) for c in s.state()["cards"]), [("1111", 1), ("3333", 1)])
            s.remove(1)
            self.assertEqual([c["last4"] for c in s.state()["cards"]], ["3333"])
            self.assertEqual({t["card"] for t in s.activity()}, {"HDFC Millennia"})
            s.add_parsed("m2", "HDFC Millennia", bill)                                                # an old bill read again does not bring it back
            self.assertEqual(len(s.state()["cards"]), 1)
            s.add_parsed("m4", "HDFC Millennia", dict(bill, day="2027-01-16"))                       # a new one does
            self.assertEqual(len(s.state()["cards"]), 2)
            s.db.close()


    def test_names_and_views(self):
        from names import tidy, FEE
        self.assertEqual([tidy(x) for x in ("UPI-EXAMPLE CAFE 123456789012", "shop@upi EXAMPLE SHOP", "Third Wave Coffee", "RAZ*EXAMPLE STORE IN", "")],
                         ["Example Cafe", "Example Shop", "Third Wave Coffee", "Example Store", "No description"])
        self.assertTrue(FEE.search("IGST ON FEE") and not FEE.search("EXAMPLE COFFEE"))
        with tempfile.TemporaryDirectory() as d:
            s = Store(d + "/t.db")
            s.add_alert("a", "axis", dict(kind="spend", last4="1111", amount=300, day="2026-12-01", merchant="CAFE"))
            s.add_alert("b", "axis", dict(kind="spend", last4="1111", amount=700, day="2026-12-20", merchant="LATER"))
            s.add_parsed("m", "Flipkart Axis", dict(issuer="axis", last4="1111", day="2026-12-16", due=None, total=640, minimum=0, previous=0, rounded=0, ok=True,
                         lines=[("2026-12-01", "CAFE", 300), ("2026-12-01", "CAFE", 300), ("2026-12-02", "GST", 40)]))
            c, = s.state()["cards"]
            self.assertEqual((len(c["twice"]), sum(t["fee"] for t in c["inside"]), len(c["bills"])), (1, 1, 1))
            self.assertEqual([t["merchant"] for t in s.activity()], ["Later", "GST on charges", "Cafe", "Cafe"])     # the December 1 alert is not counted again
            self.assertEqual(len(s.bill(c["bills"][0]["id"])["inside"]), 3)
            with self.assertRaises(ValueError):
                s.bill(99)
            for wrong in (99, 64001, "640", True):
                with self.assertRaises(ValueError):
                    s.paid_elsewhere(c["id"], wrong)
            left = s.state()["cards"][0]["statement"]["left"]
            s.paid_elsewhere(c["id"], 100)   # a part of the bill, paid in another app
            self.assertEqual(s.state()["cards"][0]["statement"]["left"], left - 100)
            s.paid_elsewhere(c["id"])
            self.assertEqual(s.state()["cards"][0]["statement"]["left"], 0)
            with self.assertRaises(ValueError):
                s.paid_elsewhere(c["id"])
            s.db.close()


    def test_hdfc_is_paid_in_another_app(self):
        with tempfile.TemporaryDirectory() as d:
            s = Store(os.path.join(d, "t.db"))
            c = s.add_card("hdfc", "HDFC Example", "1111")
            s.set_statement(c, 50000, None)
            x, = s.state()["cards"]
            self.assertEqual((x["vpa"], x["needs"]), ("", None))
            with self.assertRaises(ValueError):   # no UPI link is ever made up
                s.start(c, 50000)
            with self.assertRaises(ValueError):
                s.add_card("hdfc", "HDFC Example", "11")
            s.db.close()

    def test_spend_on_closing_day_after_the_bill(self):
        with tempfile.TemporaryDirectory() as d:
            s = Store(d + "/t.db")
            for i, (amount, day) in enumerate([(300, "2026-12-15"), (300, "2026-12-15"), (142, "2026-12-15"), (90, "2026-12-14"), (50, "2026-11-20")]):
                s.add_alert(str(i), "hdfc", dict(kind="spend", last4="1111", amount=amount, day=day, merchant="SHOP"))
            s.add_parsed("m", "HDFC Millennia", dict(issuer="hdfc", last4="1111", day="2026-12-15", due=None, total=390, minimum=0, previous=0, rounded=0, ok=True,
                         lines=[("2026-12-15", "SHOP", 300), ("2026-12-14", "SHOP", 90)]))
            c, = s.state()["cards"]
            self.assertEqual(sorted(t["amount"] for t in c["since"]), [142, 300])      # one 300 is on the bill, the other is not
            self.assertEqual(len(s.activity()), 4)
            s.db.close()


    def test_cred_receipt(self):
        def receipt(bank, last4, amount, day="Dec 11, 2026"):
            return alerts.read("cred", f"your credit card payment was successful in 4.9 seconds {bank} \u2022\u2022\u2022\u2022 {last4}\n payment details amount paid \u20b9{amount} payment date {day} credited to card {day} transaction summary")
        self.assertIsNone(alerts.read("cred", "HDFC Bank \u2022\u2022\u2022\u2022 1111 bill summary total amount due \u20b9500.00 due date Dec 21, 2026"))
        self.assertIsNone(alerts.read("hdfc", "HDFC Bank \u2022\u2022\u2022\u2022 1111 payment details amount paid \u20b9500.00 payment date Dec 11, 2026 credited to card Dec 11, 2026"))
        with tempfile.TemporaryDirectory() as d:
            s = Store(d + "/t.db")
            for i, l in (("hdfc", "1111"), ("axis", "2222"), ("idfc", "3333"), ("icici", "4444")):
                s.db.execute("insert into cards(issuer,label,last4,vpa) values(?,?,?,'x@y')", (i, i, l))
                s.add_statement(s.one("select max(id) n from cards")["n"], 50000, "2026-12-21", None, "2026-12-01", "bill" + i)
            left = lambda: {c["issuer"]: c["statement"]["left"] for c in s.state()["cards"]}
            s.start(1, 50000)
            for n, (b, l) in enumerate((("HDFC Bank", "1111"), ("Axis Bank", "2222"), ("IDFC First Bank", "3333"), ("ICICI Bank", "4444"), ("HDFC Bank", "9999"))):
                s.add_alert(f"c{n}", "cred", receipt(b, l, "300.00"))
            self.assertEqual(left(), dict.fromkeys(("hdfc", "axis", "idfc", "icici"), 20000))
            s.add_alert("b1", "icici", dict(kind="payment", last4="4444", amount=30000, day="2026-12-13", merchant="Payment received"))   # the bank's own mail about it
            self.assertEqual(left()["icici"], 20000)
            s.add_alert("b2", "icici", dict(kind="payment", last4="4444", amount=20000, day="2026-12-13", merchant="Payment received"))
            s.add_alert("c9", "cred", receipt("ICICI Bank", "4444", "200.00", "Dec 12, 2026"))
            self.assertEqual(left()["icici"], 0)
            self.assertEqual(len(s.state()["cards"]), 4)
            s.add_alert("c10", "cred", receipt("HDFC Bank", "1111", "500.00", "Dec 30, 2099"))
            self.assertEqual(s.confirm(), 0)      # money sent through CRED does not prove a UPI ID of ours
            s.db.close()

    def test_same_payment_mailed_again(self):
        with tempfile.TemporaryDirectory() as d:
            s = Store(d + "/t.db")
            p = dict(kind="payment", last4="1111", amount=200, day="2026-12-27", merchant="Payment")
            for m, x in (("a", p), ("b", p), ("c", dict(p, amount=300)), ("d", dict(p, day="2026-12-28"))):
                self.assertTrue(s.add_alert(m, "icici", x))
            self.assertEqual(sorted(r["amount"] for r in s.state()["cards"][0]["received"]), [200, 200, 300])
            s.db.close()

    def test_groups(self):
        from groups import group
        from names import tidy
        for raw, want in {"ZOMATOMumbai": ("Zomato", "Food and dining"), "5% Swiggy Cash Back": ("Swiggy cashback", "Cashback"), "InstamartGurugram": ("Swiggy Instamart", "Groceries"),
                          "EMI Lenskart Solutionspune + 11": ("Lenskart", "Shopping"), "SGST 9% ON FEE": ("GST on charges", "Fees and charges"), "EXAMPLE PERSON": ("Example Person", None),
                          "AMAZON GROCERY MUMBAI": ("Amazon Grocery", "Groceries"), "EMI EXAMPLE RETAILPUNE + 12": ("Example Retail", None)}.items():
            self.assertEqual((tidy(raw), group(raw)), want)
        with tempfile.TemporaryDirectory() as d:
            s = Store(d + "/t.db")
            s.add_alert("a", "axis", dict(kind="spend", last4="1111", amount=300, day="2026-12-01", merchant="EXAMPLE PERSON"))
            s.set_group("Example Person", "Home")
            self.assertEqual(Store(d + "/t.db").activity()[0]["group"], "Home")
            with self.assertRaises(ValueError):
                s.set_group("X", "Nonsense")
            s.db.close()


if __name__ == "__main__":
    unittest.main()
