"""Statement PDF -> bill and lines. Every bank prints its own sum, so each statement is proved: lines must add up to it.

read(issuer, path, password) -> dict(last4, day, due, total, minimum, previous, debits, credits, lines, ok)
Money is in paise. A line is (day, text, amount), negative for money in. ok is False if anything does not add up.
"""
import datetime as dt, logging, re

M = r"([0-9][0-9,]*\.[0-9]{2})"


N = r"(-?[0-9][0-9,]*\.[0-9]{2})"


def p(s):
    r, d = s.replace(",", "").lstrip("-").split(".")
    return (int(r) * 100 + int(d)) * (-1 if s.startswith("-") else 1)


def day(s):
    s = re.sub(r"[ ,/-]+", " ", s).strip().title()
    for f in ("%d %m %Y", "%d %b %Y", "%B %d %Y", "%d %b %y", "%d %B %Y", "%b %d %Y"):
        try:
            return dt.datetime.strptime(s, f).date().isoformat()
        except ValueError:
            pass
    raise ValueError("date not understood")


SEEN = dict(zip("ARSTUVWXYZ", "0123456789"))


def visible(chars):
    """Since December 2026 ICICI draws amounts in a font where A is 0, R is 1 ... Z is 9, on top of hidden digits that are wrong.
    Keep what a person sees: translate the drawn copy, drop whatever lies under it."""
    is_drawn = lambda c: "VartaSet" in c["fontname"]
    mid = lambda c: (c["top"] + c["bottom"]) / 2
    rows = {}
    for c in chars:
        rows.setdefault(int(mid(c)), []).append(c)
    near = lambda c: [d for y in range(int(mid(c)) - 3, int(mid(c)) + 4) for d in rows.get(y, []) if is_drawn(d) != is_drawn(c) and abs(mid(d) - mid(c)) < 3]
    out = []
    for c in chars:
        if is_drawn(c):
            # sits slightly off its row, which would read as a separate line: give it the height of its nearest neighbour
            n = min(near(c), key=lambda d: abs(d["x0"] - c["x0"]), default=c)
            out.append(dict(c, text=SEEN.get(c["text"], c["text"]), top=n["top"], bottom=n["bottom"], doctop=n.get("doctop", 0)))
        elif c["text"] in "` " or not any(min(c["x1"], d["x1"]) - max(c["x0"], d["x0"]) > 0.2 for d in near(c)):
            out.append(c)
    return out


def pages(path, password):
    import pdfplumber
    logging.getLogger("pdfminer").setLevel(logging.ERROR)
    with pdfplumber.open(path, password=password) as d:
        out = []
        for x in d.pages:
            x = x.dedupe_chars(tolerance=1)
            out.append(pdfplumber.utils.extract_text(visible(x.chars)) or "")
        return out


def find(pat, text, flags=re.S):
    m = re.search(pat, text, flags)
    if not m:
        raise ValueError("missing: " + pat[:40])
    return m


def unwrap(text, lines, blank, other):
    """A long description wraps above and below its own amount, leaving that row blank. Put it back."""
    rows, out = text.split("\n"), []
    found = [" ".join(rows[j].strip() for j in (n - 1, n + 1) if 0 <= j < len(rows) and not re.search(other, rows[j]))
             for n, r in enumerate(rows) if re.match(blank, r)]
    return [(d, t or (found.pop(0) if found else ""), a) for d, t, a in lines]


def hdfc(text):
    head = text[:text.find("DATE & TIME")] if "DATE & TIME" in text else text
    s = find(rf"FINANCE CHARGES.*?C ?{N}\s+C ?{N}\s+C ?{N}\s*\+\s*C ?{N}\s*\+\s*C ?{N}\s*=", head)
    total, prev, cred, deb, fin = map(p, s.groups())
    lines = [(day(d), t.strip(), (-1 if c else 1) * p(a)) for d, t, c, a in
             re.findall(rf"^(\d\d/\d\d/\d{{4}}) ?\| ?\d\d:\d\d (.*?)\s*(\+ ?)?C ?{M}(?: l)?\s*$", text, re.M)]
    lines = unwrap(text, lines, rf"\d\d/\d\d/\d{{4}} ?\| ?\d\d:\d\d\s+(?:\+ ?)?C ?{M}(?: l)?\s*$", r"^\d\d/\d\d/\d{4} ?\||DATE & TIME|^Page |^\*|^(?:Domestic|International) Transactions")
    due = find(rf"DUE DATE.*?C ?{M}(?: (\d\d \w{{3}}, \d{{4}}))?", head)
    return dict(last4=find(r"Credit Card No\. [\dX]+?(\d{4})\b", head)[1], day=day(find(r"Statement Date (\d\d \w{3}, \d{4})", head)[1]), due=day(due[2]) if due[2] else None, minimum=p(due[1]),
                total=total, previous=prev, credits=cred, debits=deb + fin, lines=lines)


def idfc(text):
    g = lambda w, sign: p(find(rf"{w}\s*{sign}\s*r ?{M}", text)[1])
    prev = find(rf"Opening Balance\s+r ?{M}( CR)?", text)
    deb = g("Purchases", r"\+") + g("EMI & Other Debits", r"\+")
    top = find(rf"Payment Due Date.*?r ?{M}( [DC]R)? r ?{M}(?: [DC]R)? r ?[\d,.]+ (\d\d/\w{{3}}/\d{{4}}) (\d\d/\w{{3}}/\d{{4}}) - (\d\d/\w{{3}}/\d{{4}})", text)
    lines = [(day(d), t.strip(), (-1 if k == "CR" else 1) * p(a)) for d, t, a, k in
             re.findall(rf"^(\d\d \w{{3}} \d\d) (.*?)\s*{M} (DR|CR)\s*$", text, re.M)]
    lines = unwrap(text, lines, rf"\d\d \w{{3}} \d\d {M} (?:DR|CR)\s*$", r"^\d\d \w{3} \d\d |Payments & Other|Purchases, |Card Number|^Transaction |^Date ")
    return dict(last4=find(r"Card Number: X+ ?(\d{4})", text)[1], day=day(top[6]), due=day(top[4]), minimum=p(top[3]), total=p(top[1]) * (-1 if top[2] == " CR" else 1),
                previous=p(prev[1]) * (-1 if prev[2] else 1), credits=g("Payments & Refunds", "-"), debits=deb, lines=lines)


def axis(text):
    top = find(rf"Payment Due Date.*?{M}(?: Dr| Cr)? {M}(?: Dr| Cr)? \d\d/\d\d/\d{{4}} - (\d\d/\d\d/\d{{4}}) (\d\d/\d\d/\d{{4}}) (\d\d/\d\d/\d{{4}})", text)
    s = find(rf"Previous Balance.*?{M}( Dr| Cr)? {M} {M} {M} {M} {M} {M}( Cr)?", text)
    prev, pay, cred, buy, cash, other, total = [p(s[i]) for i in (1, 3, 4, 5, 6, 7, 8)]
    lines = [(day(d), t.strip(), (-1 if k == "Cr" else 1) * p(a)) for d, t, a, k, _ in
             re.findall(rf"^(\d\d/\d\d/\d{{4}}) (.*?)\s*{M} (Dr|Cr)(?: {M} (?:Dr|Cr))?\s*$", text, re.M)]   # some cards add a cashback column
    return dict(last4=find(r"\d{6}\*+(\d{4})", text)[1], day=day(top[5]), due=day(top[4]), minimum=p(top[2]), total=total * (-1 if s[9] else 1),
                previous=prev * (-1 if s[2] == " Cr" else 1), credits=pay + cred, debits=buy + cash + other, lines=lines)


def icici(text):
    text = re.sub(r"`[ARSTUVWXYZ]+`", "`", text).replace("`", "")   # a hidden character can stick out between the two rupee signs
    s = find(rf"Total Amount due Previous Balance Purchases / Charges Cash Advances Payments / Credits\s*{N}(?: CR)? = \+ \+ -\s*{N}(?: CR)? {N} {N} {N}", text)
    total, prev, buy, cash, cred = map(p, s.groups())
    date = r"(?:[^\n]*\n){1,4}?([A-Z][a-z]+ \d{1,2}, \d{4})"   # a line of side text can come in between
    due = re.search("PAYMENT DUE DATE" + date, text)
    # text, then reward points, then the amount in a foreign currency if any, then rupees
    lines = [(day(d), re.sub(r" -?\d+(?: [\d,.]+ [A-Z]{3})?$", "", t.strip()), (-1 if k else 1) * p(a)) for d, t, a, k in
             re.findall(rf"(\d\d/\d\d/\d{{4}}) \d{{9,}} (.*?) {M}( CR)?\s*$", text, re.M)]
    return dict(last4=find(r"\b\d{4}X{8}(\d{4})", text)[1], day=day(find("STATEMENT DATE" + date, text)[1]), due=day(due[1]) if due else None,
                minimum=p(find(rf"Minimum Amount due[^\n]*\n\D*?{M}", text)[1]), total=total, previous=prev, credits=cred, debits=buy + cash, lines=lines)


READ = dict(icici=icici, hdfc=hdfc, idfc=idfc, axis=axis)


def check(s):
    plus = sum(a for _, _, a in s["lines"] if a > 0)
    minus = -sum(a for _, _, a in s["lines"] if a < 0)
    s["rounded"] = s["total"] - (s["previous"] + s["debits"] - s["credits"])   # HDFC rounds its total to the rupee
    s["sum_ok"] = s["rounded"] == 0 or (s["issuer"] == "hdfc" and abs(s["rounded"]) <= 50 and s["total"] % 100 == 0)
    s["ok"] = s["sum_ok"] and (plus, minus) == (s["debits"], s["credits"])
    s["off"] = (plus - s["debits"], minus - s["credits"])
    return s


def read(issuer, path, password):
    return check(dict(READ[issuer]("\n".join(pages(path, password))), issuer=issuer))
