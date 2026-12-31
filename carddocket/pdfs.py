"""Statement PDFs: is this mail a card statement, which card is it, and which password opens it."""
import re

NAMES = [(i, n, re.compile(p, re.I)) for i, p, n in [
    ("axis", r"flipkart", "Flipkart Axis"), ("axis", r"samsung", "Samsung Axis"), ("axis", r"airtel", "Airtel Axis"), ("axis", r"my ?zone", "Axis My Zone"), ("axis", r"magnus", "Axis Magnus"),
    ("axis", r"\batlas\b", "Axis Atlas"), ("axis", r"\bace\b", "Axis Ace"), ("axis", r"\bneo\b", "Axis Neo"), ("axis", r"\bselect\b", "Axis Select"),
    ("icici", r"amazon", "Amazon Pay ICICI"), ("icici", r"coral", "ICICI Coral"), ("icici", r"rubyx", "ICICI Rubyx"), ("icici", r"sapphiro", "ICICI Sapphiro"), ("icici", r"emeralde", "ICICI Emeralde"),
    ("icici", r"hpcl", "HPCL ICICI"), ("icici", r"make ?my ?trip", "MakeMyTrip ICICI")]]


def is_statement(issuer, subject):
    return bool(issuer and re.search(r"credit card", subject, re.I) and re.search(r"statement|ending xx", subject, re.I))


def product(issuer, subject):
    """The card's name, from the subject line. None if it does not say; the user can always rename a card."""
    known = next((n for i, n, p in NAMES if i == issuer and p.search(subject)), None)
    m = re.search(r"HDFC Bank\s*[-–]\s*(\S.{1,24}?)\s+(?:HDFC Bank\s+)?Credit Card Statement", subject, re.I) if issuer == "hdfc" else \
        re.search(r"FIRST (Wealth|Select|Classic|Millennia|Power\+?|SWYP|WOW!?|Mayura|Ashva)\b", subject, re.I) if issuer == "idfc" else None
    return known or (f"{dict(hdfc='HDFC', idfc='IDFC FIRST')[issuer]} {m[1]}" if m else None)


def candidates(name, born, last4s=()):
    """What the banks' own mails describe: 4 letters of the name with the birth date or the card's last 4 digits, or the birth date alone."""
    words = re.sub(r"[^A-Za-z ]", "", re.sub(r"(?i)^\s*(mr|mrs|ms|dr)\.?\s+", "", name)).split()
    heads = dict.fromkeys(h for h in ("".join(words)[:4], words[0][:4] if words else "", words[-1][:4] if words else "") if h)
    dates = [born.strftime(f) for f in ("%d%m", "%d%m%Y", "%d%m%y", "%Y")]
    return list(dict.fromkeys([c + d for h in heads for d in dates + list(last4s) for c in (h.lower(), h.upper(), h.title())] + dates))


def opens(path, passwords):
    """The first password that opens this PDF ("" if it has none), or None."""
    from pdfminer.pdfdocument import PDFDocument, PDFPasswordIncorrect
    from pdfminer.pdfparser import PDFParser
    for k in dict.fromkeys(["", *passwords]):
        with open(path, "rb") as f:
            try:
                PDFDocument(PDFParser(f), k)
                return k
            except PDFPasswordIncorrect:
                pass
    return None
