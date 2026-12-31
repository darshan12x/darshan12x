import datetime as dt, http.client, json, os, sys, tempfile, threading, unittest
from unittest import mock
from http.server import ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "carddocket"))
import server
from issuers import build_vpa, mask
from store import Store, next_bill

MOB, PAN = "9812345678", "4111111111111111"


class Vpa(unittest.TestCase):
    def test_formats(self):
        self.assertEqual(build_vpa("axis", "1111", MOB), "cc.9198123456781111@axisbank")
        self.assertEqual(build_vpa("icici", "1111", MOB), "ccpay.98123456781111@icici")
        self.assertEqual(build_vpa("idfc", "1111", number="4111 1111 1111 1111"), PAN + ".cc@idfcbank")

    def test_rejects(self):
        for a in [("hdfc", "1111"), ("axis", "1111", "123"), ("idfc", "1111", "", "4111111111111112"), ("idfc", "2222", "", PAN),
                  ("hdfc", "1111", "", "", "a@b&am=9"), ("x", "1111"), ("axis", "11")]:
            with self.assertRaises(ValueError, msg=a):
                build_vpa(*a)

    def test_hdfc_and_one_number_for_all(self):
        with self.assertRaisesRegex(ValueError, "no known UPI ID"):   # never build one HDFC has not published
            build_vpa("hdfc", "1111", number=PAN)
        self.assertEqual(build_vpa("hdfc", "1111", vpa="made.up@example"), "made.up@example")
        with self.assertRaises(ValueError):
            build_vpa("idfc", "5904", number="30569309025904")
        with tempfile.TemporaryDirectory() as d:
            s = Store(d + "/t.db")
            for i, l in (("icici", "1111"), ("axis", "2222"), ("icici", "3333"), ("idfc", "4444")):
                s.db.execute("insert into cards(issuer,label,last4,vpa) values(?,?,?,?)", (i, l, l, "own@example" if l == "3333" else ""))
            s.set_vpa(1, mobile="9000000000", others=True)
            self.assertEqual([c["vpa"] for c in s.all("select vpa from cards order by id")], ["ccpay.90000000001111@icici", "cc.9190000000002222@axisbank", "own@example", ""])
            self.assertFalse(s.one("select 1 from cards where verified_at is not null"))
            s.db.close()

    def test_mail_confirms_a_payment(self):
        with tempfile.TemporaryDirectory() as d:
            s = Store(d + "/t.db")
            for i, l in (("icici", "1111"), ("axis", "2222")):
                s.set_statement(s.add_card(i, i, l, MOB), 50000, "2027-01-05")
            s.start(1, 100); s.start(2, 100)
            pay = lambda c, n, day: s.db.execute("insert into transactions(card_id,day,merchant,amount,gmail_id,kind) values(?,?,'Payment',?,?,'payment')", (c, day, n, f"{c}{n}{day}"))
            pay(1, 100, "2020-01-01"); pay(1, 500, "2099-01-01"); pay(2, 100, "2020-01-01")
            self.assertEqual(s.confirm(), 0)                       # old, or another amount
            pay(1, 100, "2099-01-01")
            self.assertEqual((s.confirm(), s.confirm()), (1, 0))
            self.assertEqual([bool(c["verified_at"]) for c in s.all("select verified_at from cards order by id")], [True, False])
            s.db.close()

    def test_next_bill(self):
        T = dt.date.fromisoformat
        for days, today, want in ((["2026-12-15", "2026-11-15"], "2026-12-27", ("2027-01-15", True)),
                                  (["2026-12-01"], "2027-01-03", ("2027-01-01", True)),              # late, not skipped
                                  (["2026-10-01", "2026-09-01"], "2026-12-27", ("2027-01-01", False)),
                                  (["2027-01-31", "2026-12-31"], "2027-02-01", ("2027-02-28", True)),
                                  (["2027-02-28", "2027-01-31"], "2027-03-01", ("2027-03-31", True)),
                                  (["2027-02-14", "2027-01-14"], "2027-03-01", ("2027-03-14", True))):
            self.assertEqual(next_bill(days, T(today)), dict(day=want[0], sure=want[1]))
        self.assertIsNone(next_bill([]))

    def test_mask(self):
        self.assertNotIn("41111", mask(PAN + ".cc@idfcbank"))


class Rules(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.s = Store(self.d.name + "/t.db")
        self.c = self.s.add_card("axis", "Ace & co", "1111", MOB)

    def tearDown(self):
        self.s.db.close()
        self.d.cleanup()

    def test_link(self):
        with self.assertRaises(ValueError):
            self.s.start(self.c, 100)       # no bill yet
        self.s.set_statement(self.c, 50000, "2027-01-05")
        q = parse_qs(urlsplit(self.s.start(self.c, 100)["link"]).query)
        self.assertEqual((q["am"], q["pa"], q["pn"], q["cu"]), (["1.00"], ["cc.9198123456781111@axisbank"], ["Ace & co"], ["INR"]))

    def test_no_double_or_over_payment(self):
        self.s.set_statement(self.c, 123456, "2027-01-05")
        self.s.finish(self.s.start(self.c, 500)["id"], "failed")   # counts for nothing
        self.s.finish(self.s.start(self.c, 100)["id"], "paid")
        left = 123456 - 100
        for bad in (left + 1, 0, -100, 1.5, True, None, "100"):
            with self.assertRaises(ValueError):
                self.s.start(self.c, bad)
        r = self.s.start(self.c, left)
        self.assertIn("am=1233.56", r["link"])
        with self.assertRaises(ValueError):
            self.s.start(self.c, 100)
        self.s.finish(r["id"], "paid")
        with self.assertRaises(ValueError):
            self.s.finish(r["id"], "failed")
        self.assertEqual(self.s.state()["cards"][0]["statement"]["left"], 0)
        with self.assertRaises(ValueError):
            self.s.start(self.c, 100)

    def test_changed_vpa_is_unproved(self):
        self.s.set_statement(self.c, 50000, "2027-01-05")
        self.s.finish(self.s.start(self.c, 100)["id"], "paid")
        self.assertTrue(self.s.state()["cards"][0]["tested"])
        self.s.set_vpa(self.c, "other@axisbank")
        self.assertFalse(self.s.state()["cards"][0]["tested"])

    def test_inside_a_bill(self):
        self.s.set_statement(self.c, 100000, "2027-01-05")
        sid = self.s.statement(self.c)["id"]
        self.s.add_transaction(self.c, "2026-12-20", "EXAMPLE COFFEE PUNE", 60000, sid)
        self.s.add_transaction(self.c, "2026-12-21", "Refund", -10000, sid)
        self.s.add_transaction(self.c, "2026-12-26", "Catalog Store", 500)
        c = self.s.state()["cards"][0]
        self.assertEqual((c["gap"], len(c["inside"]), len(c["since"])), (50000, 2, 1))
        self.assertEqual([t["group"] for t in c["inside"] + c["since"]], [None, "Coffee", None])


class Http(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        with mock.patch("settings.DATA", self.d.name):
            self.app = server.App()
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), server.handler(self.app))
        threading.Thread(target=self.srv.serve_forever, kwargs=dict(poll_interval=.01), daemon=True).start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.app.store.db.close()
        self.d.cleanup()

    def call(self, method, path, body=None, **h):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_port, timeout=5)
        c.request(method, path, json.dumps(body) if body is not None else None, {k.replace("_", "-"): v for k, v in h.items()})
        r = c.getresponse()
        out = r.status, r.read(), r.getheader("Set-Cookie")
        c.close()
        return out

    def test_guards_and_flow(self):
        X = dict(X_CardDocket="1")
        self.assertEqual(self.call("GET", "/")[0], 200)
        self.assertEqual(self.call("GET", "/", Host="evil.com")[0], 421)
        self.assertEqual(self.call("GET", "/api/state", Host="evil.com")[0], 421)
        self.assertEqual(self.call("POST", "/api/cards", {})[0], 403)                      # a page on another site cannot send our header
        self.app.name = "mini"
        for host, code in (("mini:4840", 200), ("mini.tail1.ts.net:4840", 200), ("mini.evil.com", 421), ("minix.a.ts.net", 421)):
            self.assertEqual(self.call("GET", "/api/state", Host=host)[0], code, host)
        self.assertEqual(self.call("POST", "/api/cards", dict(issuer="idfc", label="W", last4="1111", number=PAN), **X)[0], 200)
        self.assertNotIn(PAN.encode(), self.call("GET", "/api/state", **X)[1])
        self.assertEqual(self.call("POST", "/api/cards/1/pay", dict(amount=100), **X)[0], 400)
        self.assertEqual(self.call("POST", "/api/cards/1/statement", dict(total=5000, due="2027-01-05"), **X)[0], 200)
        self.assertEqual(self.call("POST", "/api/cards/1/pay", dict(amount=100), **X)[0], 200)
        self.assertEqual(self.call("GET", "/server.py", **X)[0], 404)

    def test_demo_cannot_pay_or_connect(self):
        with tempfile.TemporaryDirectory() as d:
            app = server.App(d)
            cards = app.get("/api/state")["cards"]
            self.assertEqual((len(cards), {c["gap"] for c in cards}), (5, {0}))
            for c in cards:
                self.assertTrue(c["vpa"].endswith("@example") if c["needs"] else c["vpa"] == "")
                if c["statement"]["left"] and c["needs"]:
                    r = app.post(f"/api/cards/{c['id']}/pay", dict(amount=100))
                    self.assertEqual((r["link"], r["qr"], app.post(f"/api/payments/{r['id']}/again", {})["link"]), (None, None, None))
            with self.assertRaises(ValueError):
                app.post("/api/setup/gmail", {})
            app.store.db.close()
        self.assertEqual(self.call("GET", "/logo.svg")[0], 200)

    def test_pay_again_rename_remove(self):
        post = lambda p, **b: self.app.post(p, b)
        c = post("/api/cards", issuer="axis", label="One", last4="1111", mobile=MOB)["id"]
        post(f"/api/cards/{c}/statement", total=5000, due="2027-01-05")
        r = post(f"/api/cards/{c}/pay", amount=100)
        self.assertEqual(post(f"/api/payments/{r['id']}/again"), r)
        self.assertEqual({len(x) for x in r["qr"]}, {len(r["qr"])})
        with self.assertRaises(ValueError):
            post(f"/api/cards/{c}/remove")              # a payment is still open
        post(f"/api/payments/{r['id']}/finish", status="failed")
        with self.assertRaises(ValueError):
            post(f"/api/payments/{r['id']}/again")
        post(f"/api/cards/{c}/rename", label="Two")
        self.assertEqual(self.app.store.state()["cards"][0]["label"], "Two")
        post(f"/api/cards/{c}/remove")
        self.assertEqual(self.app.store.state()["cards"], [])
        self.assertEqual(post("/api/cards", issuer="axis", label="Three", last4="1111", mobile=MOB)["id"], c)


if __name__ == "__main__":
    unittest.main()
