"""SQLite store and the payment rules. Money is integer paise."""
import re, datetime as dt, os, sqlite3, urllib.parse
from alerts import VIA_CRED
from groups import ALL, group
from names import FEE, tidy
from issuers import ISSUERS, build_vpa, mask

SCHEMA = """
create table if not exists cards(id integer primary key, issuer text not null, label text not null, last4 text not null,
  vpa text not null, verified_at text, unique(issuer, last4));
create table if not exists statements(id integer primary key, card_id integer references cards(id), gmail_id text unique,
  day text not null, total integer, minimum integer, due text, subject text);
create table if not exists payments(id integer primary key, card_id integer not null references cards(id),
  statement_id integer references statements(id), kind text not null, amount integer not null,
  status text not null default 'started', vpa text not null, at text not null);
create table if not exists transactions(id integer primary key, card_id integer not null references cards(id),
  statement_id integer references statements(id), day text not null, merchant text not null, amount integer not null);
"""


# A credit line that is your own bill payment; any other credit is a refund or cashback
PAYMENT = re.compile(r"payment|pymt|\bbbps\b|\bbppy\b|autopay|auto debit|netbanking|tele transfer|\bneft\b|\bimps\b", re.I)


def now():
    return dt.datetime.now().isoformat(timespec="seconds")


def next_bill(days, today=None):
    """When the next bill should come. days: past bill dates, newest first; banks bill on the same day every month.
    sure is False once a month went by without one: the bank skips a card that was not used."""
    if not days:
        return None
    today, last = today or dt.date.today(), dt.date.fromisoformat(days[0])
    end = (last + dt.timedelta(1)).day == 1
    want = max(int(d[8:]) for d in days[:4]) if end else last.day   # 30 April can belong to a card that bills on the 31st

    def step(d):
        first = (d.replace(day=1) + dt.timedelta(32)).replace(day=1)
        size = ((first + dt.timedelta(32)).replace(day=1) - first).days
        return first.replace(day=min(want, size))
    n, sure = step(last), True
    if n < today - dt.timedelta(7):
        sure = False
        while n < today:
            n = step(n)
    return dict(day=n.isoformat(), sure=sure)


def upi(vpa, name, amount, note):
    """The link that opens a UPI app with everything filled in."""
    return "upi://pay?" + urllib.parse.urlencode(dict(pa=vpa, pn=name, am=f"{amount // 100}.{amount % 100:02d}", cu="INR", tn=note), quote_via=urllib.parse.quote, safe="@")


class Store:
    def __init__(self, path):
        os.close(os.open(path, os.O_CREAT | os.O_RDWR, 0o600))
        self.db = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("pragma foreign_keys=on")
        self.db.execute("pragma busy_timeout=10000")   # the sync job writes from its own process
        self.db.executescript(SCHEMA)
        if "gmail_id" not in {r["name"] for r in self.db.execute("pragma table_info(transactions)")}:
            self.db.execute("alter table transactions add column gmail_id text")
            self.db.execute("alter table transactions add column kind text not null default 'spend'")
        if "previous" not in {r["name"] for r in self.db.execute("pragma table_info(statements)")}:
            for col in ("previous", "rounded", "proved"):   # proved: every line adds up to the bank's own total
                self.db.execute(f"alter table statements add column {col} integer not null default 0")
            self.db.execute("alter table cards add column product text")
        if "hidden" not in {r["name"] for r in self.db.execute("pragma table_info(cards)")}:
            self.db.execute("alter table cards add column hidden integer not null default 0")
        self.db.execute("create unique index if not exists tx_mail on transactions(gmail_id)")
        self.db.execute("create table if not exists shop_groups(name text primary key, grp text not null)")
        self.mine = {r["name"]: r["grp"] for r in self.db.execute("select * from shop_groups")}
        self.db.execute("create table if not exists mails(gmail_id text primary key, result text not null, at text not null)")

    def one(self, q, *a):
        r = self.db.execute(q, a).fetchone()
        return dict(r) if r else None

    def all(self, q, *a):
        return [dict(r) for r in self.db.execute(q, a)]

    def card(self, cid):
        c = self.one("select * from cards where id=?", cid)
        if not c:
            raise ValueError("No such card")
        return c

    def add_card(self, issuer, label, last4, mobile="", number="", vpa=""):
        if issuer in ISSUERS and not ISSUERS[issuer]["needs"] and not vpa and re.fullmatch("[0-9]{4}", last4):
            v = ""   # a card that is paid in its bank's own app
        else:
            v = build_vpa(issuer, last4, mobile, number, vpa)
        try:
            return self.db.execute("insert into cards(issuer,label,last4,vpa) values(?,?,?,?)",
                                   (issuer, label or ISSUERS[issuer]["name"], last4, v)).lastrowid
        except sqlite3.IntegrityError:
            c = self.one("select id from cards where issuer=? and last4=? and hidden=1", issuer, last4)
            if not c:
                raise ValueError("That card is already here")
            self.db.execute("update cards set hidden=0, label=?, vpa=?, verified_at=null where id=?", (label or ISSUERS[issuer]["name"], v, c["id"]))
            return c["id"]

    def set_vpa(self, cid, vpa="", mobile="", number="", others=False):
        """A changed UPI ID is unproved until the bank confirms a payment to it. others: give the same mobile number to the cards that need one and have no UPI ID yet."""
        c = self.card(cid)
        self.db.execute("update cards set vpa=?, verified_at=null where id=?", (build_vpa(c["issuer"], c["last4"], mobile, number, vpa), cid))
        if others and mobile and not vpa:
            for o in self.all("select * from cards where coalesce(vpa,'')=''"):
                if ISSUERS[o["issuer"]]["needs"] == "mobile":
                    self.set_vpa(o["id"], mobile=mobile)

    def confirm(self):
        """A signed bank mail or a statement shows the money on the card: settle that payment and mark the UPI ID as proved."""
        done = 0
        for p in self.all("select p.*, c.verified_at from payments p join cards c on c.id=p.card_id where p.kind='bill' and p.vpa=c.vpa "
                          "and (p.status='started' or (p.status='paid' and c.verified_at is null))"):
            if self.one("select 1 from transactions where card_id=? and kind='payment' and amount=? and day>=? and merchant<>?", p["card_id"], p["amount"], p["at"][:10], VIA_CRED):
                self.db.execute("update payments set status='paid' where id=?", (p["id"],))
                self.db.execute("update cards set verified_at=coalesce(verified_at,?) where id=?", (now(), p["card_id"]))
                done += 1
        return done

    def statement(self, cid):
        return self.one("select * from statements where card_id=? order by day desc, id desc limit 1", cid)

    def add_statement(self, cid, total, due, minimum=None, day=None, gmail_id=None, subject=None):
        return self.db.execute("insert or ignore into statements(card_id,total,due,minimum,day,gmail_id,subject) values(?,?,?,?,?,?,?)",
                               (cid, total, due, minimum, day or dt.date.today().isoformat(), gmail_id, subject)).lastrowid

    def set_statement(self, cid, total, due):
        if total < 0:
            raise ValueError("Enter the bill amount")
        self.card(cid)
        s = self.statement(cid)
        if s and s["total"] is None:
            self.db.execute("update statements set total=?, due=? where id=?", (total, due, s["id"]))
        else:
            self.add_statement(cid, total, due)

    def card_for(self, issuer, last4):
        """The card an alert names. A new one is added by itself, without a UPI ID, so it cannot be paid yet."""
        c = self.one("select id from cards where issuer=? and last4=?", issuer, last4)
        return c["id"] if c else self.db.execute("insert into cards(issuer,label,last4,vpa) values(?,?,?,'')",
                                                 (issuer, ISSUERS[issuer]["name"], last4)).lastrowid

    def named_card(self, issuer, product, last4):
        """Bank and last 4 digits decide which card it is, so two cards from one bank never mix. The name is only a label."""
        cid = self.card_for(issuer, last4)
        if product:
            self.db.execute("update cards set product=?, label=case when label=? then ? else label end where id=? and product is null", (product, ISSUERS[issuer]["name"], product, cid))
        return cid

    def rename(self, cid, label):
        self.card(cid)
        if not label.strip():
            raise ValueError("Give the card a name")
        self.db.execute("update cards set label=? where id=?", (label.strip()[:24], cid))

    def remove(self, cid):
        """Out of sight, for a replaced or closed card. Its history stays, and a new bill brings it back."""
        if self.one("select 1 from payments where card_id=? and status='started'", cid):
            raise ValueError("Say whether the last payment went through first")
        self.db.execute("update cards set hidden=1 where id=?", (cid,))

    def add_parsed(self, gmail_id, product, s):
        """s: what statements.read returned. The whole bill goes in, or nothing."""
        self.db.execute("begin immediate")
        try:
            cid = self.named_card(s["issuer"], product, s["last4"])
            if not self.one("select 1 from statements where gmail_id=? or (card_id=? and day>?)", gmail_id, cid, s["day"]):
                self.db.execute("update cards set hidden=0 where id=?", (cid,))
            self.db.execute("""insert into statements(card_id,gmail_id,day,total,minimum,due,previous,rounded,proved) values(?,?,?,?,?,?,?,?,?)
                on conflict(gmail_id) do update set card_id=excluded.card_id, day=excluded.day, total=excluded.total, minimum=excluded.minimum, due=excluded.due,
                previous=excluded.previous, rounded=excluded.rounded, proved=excluded.proved""",
                            (cid, gmail_id, s["day"], s["total"], s["minimum"], s["due"], s["previous"], s["rounded"], int(s["ok"])))
            sid = self.one("select id from statements where gmail_id=?", gmail_id)["id"]
            self.db.execute("delete from transactions where statement_id=?", (sid,))
            for d, text, amount in s["lines"]:
                pay = amount < 0 and (PAYMENT.search(text) or abs(amount + s["previous"]) <= 50)   # or it clears the last bill exactly
                self.db.execute("insert into transactions(card_id,statement_id,day,merchant,amount,kind) values(?,?,?,?,?,?)",
                                (cid, sid, d, text[:80] or "No description", -amount if pay else amount, "payment" if pay else "spend"))
            self.db.execute("commit")
        except BaseException:
            self.db.execute("rollback")
            raise

    def told(self, cid, a):
        """A mail already told us about this payment: ICICI writes up to three times, and CRED's receipt comes on top of the bank's mail.
        Counting one too few only shows more to pay; one too many would hide part of a bill."""
        near = lambda n: (dt.date.fromisoformat(a["day"]) + dt.timedelta(n)).isoformat()
        cred = a["merchant"] == VIA_CRED
        return self.one("select 1 from transactions where card_id=? and kind='payment' and amount=? and gmail_id is not null and (day=? or ((? or merchant=?) and day between ? and ?))",
                        cid, a["amount"], a["day"], cred, VIA_CRED, near(-3), near(3))

    def add_alert(self, gmail_id, issuer, a):
        """a: what alerts.read returned. Each mail is recorded once; one that was not understood can be tried again."""
        self.db.execute("begin immediate")
        try:
            new = self.db.execute("insert into mails values(?,?,?) on conflict(gmail_id) do update set result=excluded.result, at=excluded.at where mails.result='unread' and excluded.result<>'unread'", (gmail_id, a["kind"] if isinstance(a, dict) else a or "unread", now())).rowcount
            cid = None
            if new and issuer == "cred" and isinstance(a, dict):   # a receipt never adds a card
                cid = (self.one("select id from cards where issuer=? and last4=?", a["issuer"], a["last4"]) or {}).get("id")
            elif new and isinstance(a, dict):
                cid = self.card_for(issuer, a["last4"])
            if cid and not (a["kind"] == "payment" and self.told(cid, a)):
                self.db.execute("insert into transactions(card_id,day,merchant,amount,gmail_id,kind) values(?,?,?,?,?,?)",
                                (cid, a["day"], a["merchant"], a["amount"], gmail_id, a["kind"]))
            self.db.execute("commit")
        except BaseException:
            self.db.execute("rollback")
            raise
        return bool(new)

    def add_transaction(self, cid, day, merchant, amount, sid=None):
        """Spends are positive, refunds negative. No statement yet = made since the last bill."""
        self.db.execute("insert into transactions(card_id,statement_id,day,merchant,amount) values(?,?,?,?,?)", (cid, sid, day, merchant, amount))

    def transactions(self, cid, sid):
        rows = self.all("select id,day,merchant,amount from transactions where card_id=? and statement_id is ? and kind='spend' order by day desc, id desc", cid, sid)
        return [self.shown(r) for r in rows]

    def shown(self, r):
        name = tidy(r["merchant"])
        return dict(r, group=self.mine.get(name.lower()) or group(r["merchant"]), merchant=name, fee=bool(r["amount"] > 0 and FEE.search(r["merchant"])))

    def set_group(self, name, g):
        """Your own choice for a shop, for every spend there, past and future."""
        name = str(name).strip().lower()
        if g not in ALL or not name or len(name) > 100:
            raise ValueError("Pick a group")
        self.db.execute("insert into shop_groups values(?,?) on conflict(name) do update set grp=excluded.grp", (name, g))
        self.mine[name] = g

    def bill(self, sid):
        """One past bill with everything on it."""
        s = self.one("select id,card_id,day,due,total,proved from statements where id=?", sid)
        if not s:
            raise ValueError("No such bill")
        return dict(s, inside=self.transactions(s["card_id"], sid), settled=self.settled(sid))

    def settled(self, sid):
        """Payments printed on a bill: they cleared the one before it."""
        return self.all("select id,day,amount,kind from transactions where statement_id=? and kind='payment' order by day desc, id desc", sid)

    def unbilled(self, cid, s):
        """Alerts the last mailed bill does not contain. Around closing day, dates alone cannot tell, so look for the same amount on the bill."""
        alerts = self.all("select id,day,merchant,amount,kind from transactions where card_id=? and statement_id is null order by day desc, id desc", cid)
        if not s or not s["gmail_id"]:
            return alerts
        edge = (dt.date.fromisoformat(s["day"]) - dt.timedelta(3)).isoformat()
        on_bill = [(r["day"], r["amount"], r["kind"]) for r in self.all("select day,amount,kind from transactions where statement_id=? and day>=?", s["id"], (dt.date.fromisoformat(edge) - dt.timedelta(3)).isoformat())]
        out = []
        for a in alerts:
            if a["day"] < edge:
                continue
            hit = next((b for b in on_bill if b[1:] == (a["amount"], a["kind"]) and abs((dt.date.fromisoformat(b[0]) - dt.date.fromisoformat(a["day"])).days) <= 3), None)
            if a["day"] <= s["day"] and hit:
                on_bill.remove(hit)
            else:
                out.append(a)
        return out

    def activity(self):
        """Everything across all cards, once: statement lines, plus alerts newer than that card's last bill."""
        rows = self.all("""select t.id,t.day,t.merchant,t.amount,t.kind,c.label card from transactions t join cards c on c.id=t.card_id
            where t.statement_id is not null and c.hidden=0""")
        for c in self.all("select id,label from cards where hidden=0"):
            rows += [dict(a, card=c["label"]) for a in self.unbilled(c["id"], self.mailed(c["id"]))]
        rows.sort(key=lambda r: (r["day"], r["id"]), reverse=True)
        return [self.shown(r) for r in rows]

    def mailed(self, cid):
        return self.one("select * from statements where card_id=? and gmail_id is not null order by day desc, id desc limit 1", cid)

    def paid(self, sid):
        return self.one("select coalesce(sum(amount),0) n from payments where statement_id=? and status='paid'", sid)["n"]

    def left(self, s):
        """What is still to pay. A payment made here also comes back as a bank alert, so take the larger of the two, not both."""
        if s["total"] is None:
            return None
        told = sum(a["amount"] for a in self.unbilled(s["card_id"], s) if a["kind"] == "payment")
        return max(0, s["total"] - max(self.paid(s["id"]), told if s["gmail_id"] else 0))

    def start(self, cid, amount):
        """Record the attempt and return the link that opens a UPI app."""
        c, s = self.card(cid), self.statement(cid)
        if self.one("select 1 from payments where card_id=? and status='started'", cid):
            raise ValueError("Say whether the last payment went through first")
        if not c["vpa"]:
            raise ValueError("Add this card's UPI ID first")
        if not s or s["total"] is None:
            raise ValueError("Add the bill amount first")
        if type(amount) is not int or not 100 <= amount <= self.left(s):
            raise ValueError(f"Enter an amount from \u20b91 to \u20b9{self.left(s) / 100:,.2f}")
        pid = self.db.execute("insert into payments(card_id,statement_id,kind,amount,vpa,at) values(?,?,?,?,?,?)",
                              (cid, s["id"], "bill", amount, c["vpa"], now())).lastrowid
        return dict(id=pid, link=upi(c["vpa"], c["label"], amount, f"Card {c['last4']}"), vpa=c["vpa"], amount=amount)

    def again(self, pid):
        """The link of a payment that is still open: the page was closed, or it was started on another device."""
        p = self.one("select * from payments where id=? and status='started'", pid)
        if not p:
            raise ValueError("That payment is already settled")
        c = self.card(p["card_id"])
        return dict(id=pid, link=upi(p["vpa"], c["label"], p["amount"], f"Card {c['last4']}"), vpa=p["vpa"], amount=p["amount"])

    def finish(self, pid, status):
        if status not in ("paid", "failed"):
            raise ValueError("Unknown status")
        if not self.db.execute("update payments set status=? where id=? and status='started'", (status, pid)).rowcount:
            raise ValueError("That payment is already settled")

    def paid_elsewhere(self, cid, amount=None):
        """Paid in another app, and the bank sent no mail about it (HDFC and Axis never do)."""
        c, s = self.card(cid), self.statement(cid)
        if self.one("select 1 from payments where card_id=? and status='started'", cid):
            raise ValueError("Say whether the last payment went through first")
        if not s or not self.left(s):
            raise ValueError("Nothing is due on this card")
        amount = self.left(s) if amount is None else amount
        if type(amount) is not int or not 100 <= amount <= self.left(s):
            raise ValueError(f"Enter an amount from \u20b91 to \u20b9{self.left(s) / 100:,.2f}")
        self.db.execute("insert into payments(card_id,statement_id,kind,amount,vpa,at,status) values(?,?,'elsewhere',?,'',?,'paid')", (cid, s["id"], amount, now()))

    def state(self):
        out = []
        for c in self.all("select * from cards where hidden=0"):
            s = self.statement(c["id"])
            if s:
                s["left"] = self.left(s)
            inside = self.transactions(c["id"], s["id"]) if s else []
            credits = self.one("select coalesce(sum(amount),0) n from transactions where statement_id=? and kind='payment'", s["id"])["n"] if s else 0
            gap = s["total"] - s["previous"] - s["rounded"] - sum(t["amount"] for t in inside) + credits if s and s["total"] is not None and (inside or credits) else None
            # Payments printed in statements, then the ones only an alert has told us about
            fresh = self.unbilled(c["id"], s)
            received = [dict(id=a["id"], day=a["day"], amount=a["amount"]) for a in fresh if a["kind"] == "payment"] + \
                self.all("select id,day,amount from transactions where card_id=? and kind='payment' and statement_id is not null order by day desc, id desc limit 30", c["id"])
            seen, twice = set(), []
            for t in inside:
                k = (t["day"], t["merchant"], t["amount"])
                if t["amount"] > 0 and not t["fee"] and k in seen:
                    twice.append(t["id"])
                seen.add(k)
            bills = self.all("select id,day,total from statements where card_id=? and total is not null order by day desc limit 24", c["id"])
            out.append(dict(bills=bills, next=next_bill([b["day"] for b in bills]), settled=self.settled(s["id"]) if s else [], twice=twice, received=received, needs=ISSUERS[c["issuer"]]["needs"], mails=bool(ISSUERS[c["issuer"]].get("mails")), inside=inside, since=[self.shown(a) for a in fresh if a["kind"] == "spend"], gap=gap,   # gap 0: the lines add up to the bill
                            payments=self.all("select id,kind,amount,status,at from payments where card_id=? order by id desc limit 30", c["id"]),
                            id=c["id"], issuer=c["issuer"], bank=ISSUERS[c["issuer"]]["name"], label=c["label"], product=c["product"] or c["label"], last4=c["last4"], vpa=mask(c["vpa"]) if c["vpa"] else "",
                            source=ISSUERS[c["issuer"]]["source"], verified=bool(c["verified_at"]), statement=s,
                            pending=self.one("select id,kind,amount from payments where card_id=? and status='started'", c["id"]),
                            tested=bool(self.one("select 1 from payments where card_id=? and kind='bill' and status='paid' and vpa=?", c["id"], c["vpa"]))))
        out.sort(key=lambda c: (not (c["statement"] and c["statement"]["left"]), (c["statement"] or {}).get("due") or "9999"))
        return dict(cards=out, groups=ALL, issuers={k: dict(name=v["name"], needs=v["needs"]) for k, v in ISSUERS.items()})
