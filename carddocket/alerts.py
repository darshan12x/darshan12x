"""Bank alert mails -> one spend or payment. Exact layouts only: a mail that does not fit is reported, never guessed."""
import datetime as dt, re

A = r"([0-9][0-9,]*(?:\.[0-9]{1,2})?)"
RULES = [  # issuer, kind, pattern with named groups
    ("hdfc", "spend", rf"Rs\.? ?(?P<amt>{A}) has been debited from your HDFC Bank (?:[\w®+]+ ){{0,4}}?Credit Card ending (?P<l4>\d{{4}}) towards (?P<who>.+?) on (?P<day>\d{{1,2}} \w{{3}}, \d{{4}}) at "),
    ("hdfc", "spend", rf"Rs\.? ?(?P<amt>{A}) (?:is|was|has been) debited from your (?:(?!Rs\.).){{0,60}}?Credit Card\s?(?:ending )?\(?(?:ending )?[xX*]*(?P<l4>\d{{4}})\)? (?:and credited )?(?:to|towards) (?P<who>.+?) on (?P<day>\d\d-\d\d-\d\d(?:\d\d)?|\d{{1,2}} \w{{3}},? \d{{4}})\b"),
    ("hdfc", "spend", rf"Rs\.? ?(?P<amt>{A}) has been debited from your RuPay Credit Card \(ending (?P<l4>\d{{4}})\) Paid to:? (?P<who>.+?) Date: (?P<day>\d\d-\d\d-\d\d)\b"),
    ("icici", "spend", rf"Credit Card XX(?P<l4>\d{{4}}) has been used for a transaction of INR (?P<amt>{A}) on (?P<day>\w{{3}} \d{{1,2}}, \d{{4}}) at [\d:]+\. Info: (?P<who>.+?)\.? The Available Credit Limit"),
    ("icici", "payment", rf"payment of INR (?P<amt>{A}) (?:(?!INR).){{0,80}}?Credit Card (?:account )?(?:\d{{4}} XXXX XXXX |XX)(?P<l4>\d{{4}})(?:(?!INR).){{0,60}}? on (?P<day>\w+ \d{{1,2}}, ?\d{{4}}|\d{{1,2}}[- /]\w+[- /]\d{{2,4}})"),
    ("idfc", "spend", rf"INR (?P<amt>{A}) (?:\w+ ){{0,2}}?spent (?:on|using|from) your IDFC FIRST (?:[\w®+]+ ){{0,4}}?Credit Card ending XX(?P<l4>\d{{4}}) at (?P<who>.+?) on (?P<day>\d{{1,2}} \w{{3}} \d{{4}})"),
    ("idfc", "payment", rf"payment of Rs\.? ?(?P<amt>{A}) (?:(?!Rs\.).){{0,40}}?received on your FIRST (?:(?!Rs\.).){{0,70}}?XX(?P<l4>\d{{4}}) on (?P<day>\d{{1,2}} \w{{3}} \d{{4}})"),
]
RULES = [(i, k, re.compile(p, re.I)) for i, k, p in RULES]
# Where these mails come from, as a Gmail search
# CRED's receipt for a bill paid there. HDFC and Axis send no mail of their own when a payment arrives.
CRED = re.compile(rf"(?P<bank>HDFC|ICICI|Axis|IDFC First) Bank\W+(?P<l4>\d{{4}}) payment details amount paid ₹ ?(?P<amt>{A}) payment date (?P<day>\w{{3}} \d\d?, \d{{4}}) credited to card \w{{3}} \d\d?, \d{{4}}", re.I)
VIA_CRED = "Paid with CRED"
SEARCH = ('{(from:cred.club subject:"bill payment was successful") (from:alerts@hdfcbank.bank.in subject:("payment was made using your credit card" OR "UPI txn")) '
          '(from:credit_cards@icici.bank.in subject:("transaction alert" OR "payment")) '
          '(from:noreply@idfcfirstbank.com subject:"debit alert") (from:idfcfirstbank.com subject:"payment received")}')


def paise(s):
    r, _, p = s.replace(",", "").partition(".")
    return int(r) * 100 + int((p + "00")[:2])


def day(s):
    s = re.sub(r"[ ,/-]+", " ", s).strip().title()
    for f in ("%d %b %Y", "%b %d %Y", "%B %d %Y", "%d %B %Y", "%d %m %y", "%d %m %Y", "%d %b %y"):
        try:
            return dt.datetime.strptime(s, f).date().isoformat()
        except ValueError:
            pass
    return None


def read(issuer, text):
    """dict(kind, last4, amount, day, merchant), "skip" for a bank account rather than a card,
    "foreign" for a spend whose rupee amount only the statement will give, or None if not understood."""
    if issuer == "cred":
        m = CRED.search(re.sub(r"\s+", " ", text))
        return dict(kind="payment", issuer=m["bank"].split()[0].lower(), last4=m["l4"], amount=paise(m["amt"]), day=day(m["day"]), merchant=VIA_CRED) if m and day(m["day"]) else None
    for i, kind, p in RULES:
        m = p.search(text) if i == issuer else None
        if m and day(m["day"]):
            who = re.sub(r"\s+", " ", m["who"]).strip(" .") if "who" in m.groupdict() else "Payment received"
            return dict(kind=kind, last4=m["l4"], amount=paise(m["amt"]), day=day(m["day"]), merchant=who[:80])
    if issuer == "icici" and re.search(r"Credit Card XX\d{4} has been used for a transaction of (?!INR)[A-Z]{3} [\d,.]+ on ", text):
        return "foreign"
    if issuer == "hdfc" and re.search(r"debited from (?:your )?(?:HDFC Bank )?(?:a/c|account)|from your (?:HDFC Bank )?(?:savings|a/c|account)", text, re.I):
        return "skip"
    return None
