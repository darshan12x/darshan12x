"""Reading statements. All of them are made up."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "carddocket"))
import statements as st

HDFC = """Credit Card No. 111111XXXXXX1111
Statement Date 16 Dec, 2026
PREVIOUS STATEMENT DUES FINANCE CHARGES TOTAL AMOUNT DUE
RECEIVED (Current Billing Cycle)
x C600.00
C1,000.00 C1,000.00 + C600.40 + C0.00 =
MINIMUM DUE DUE DATE
C200.00 05 Jan, 2027
DATE & TIME TRANSACTION DESCRIPTION AMOUNT PI
01/12/2026| 10:11 EXAMPLE CAFE C 700.40 l
02/12/2026| 00:00 PAYMENT + C 1,000.00 l
03/12/2026| 09:00 EXAMPLE EMI C -0.00 l
"""
ICICI = """1111XXXXXXXX1111
STATEMENT DATE side text
December 18, 2026
PAYMENT DUE DATE side text
more side text
January 5, 2027 side
Total Amount due Previous Balance Purchases / Charges Cash Advances Payments / Credits
`350.00 = + + -
`100.00 `400.00 `0.00 `150.00
Minimum Amount due CREDIT SUMMARY
`100.00
01/12/2026 12345678901 EXAMPLE STORE IN 4 400.00
9% 02/12/2026 12345678902 BBPS Payment received 0 150.00 CR
"""


def ch(t, x, font="Mulish"):
    return dict(text=t, x0=x, x1=x + 3, top=10, bottom=16, fontname=font)


class T(unittest.TestCase):
    def go(self, issuer, text):
        return st.check(dict(st.READ[issuer](text), issuer=issuer))

    def test_hdfc_wrong_line_is_caught(self):
        self.assertFalse(self.go("hdfc", HDFC)["ok"])                                      # 700.40 against 600.40
        s = self.go("hdfc", HDFC.replace("700.40", "600.40"))
        self.assertTrue(s["ok"])
        self.assertEqual((s["total"], s["due"], s["day"], s["last4"], s["rounded"]), (60000, "2027-01-05", "2026-12-16", "1111", -40))

    def test_icici(self):
        s = self.go("icici", ICICI)
        self.assertTrue(s["ok"])
        self.assertEqual((s["day"], s["due"]), ("2026-12-18", "2027-01-05"))
        self.assertEqual(s["lines"], [("2026-12-01", "EXAMPLE STORE IN", 40000), ("2026-12-02", "BBPS Payment received", -15000)])
        self.assertFalse(self.go("icici", ICICI.replace("`350.00", "`351.00"))["ok"])      # only HDFC may round

    def test_hdfc_wrapped_description(self):
        s = self.go("hdfc", HDFC.replace("01/12/2026| 10:11 EXAMPLE CAFE C 700.40 l", "EXAMPLE HOTEL\n01/12/2026 | 10:11 C 600.40 l\nGOA"))
        self.assertTrue(s["ok"])
        self.assertEqual([x[1] for x in s["lines"]][:2], ["EXAMPLE HOTEL GOA", "PAYMENT"])

    def test_idfc_wrapped_description(self):
        s = self.go("idfc", """Payment Due Date Statement Period
r40.00 DR r10.00 DR r1,000 05/Jan/2027 21/Nov/2026 - 20/Dec/2026
Opening Balance r100.00
Purchases + r40.00
EMI & Other Debits + r0.00
Payments & Refunds - r100.00
Card Number: XXXX 1111
Purchases, EMIs & Other Debits
05 Dec 26 EXAMPLE SHOP 40.00 DR
Payments & Other Credits
EXAMPLE BBPS PAYMENT
06 Dec 26 100.00 CR
REF""")
        self.assertTrue(s["ok"])
        self.assertEqual([x[1] for x in s["lines"]], ["EXAMPLE SHOP", "EXAMPLE BBPS PAYMENT REF"])

    def test_reads_what_is_drawn_not_what_is_hidden(self):
        chars = [ch("9", 1), ch("R", 1, "VartaSet3"), ch("5", 5), ch("A", 5, "VartaSet3"), ch("7", 40)]
        self.assertEqual("".join(c["text"] for c in st.visible(chars)), "107")


if __name__ == "__main__":
    unittest.main()
