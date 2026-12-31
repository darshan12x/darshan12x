"""Bank text -> a name a person would recognise. For display only; the original stays in the database."""
import re
from groups import brand

FEE = re.compile(r"\b(late (?:payment )?fee|finance charge|interest|annual fee|joining fee|membership fee|over ?limit|(?:processing|markup|mark up|surcharge|convenience|conversion) fee|fee|surcharge|[ics]gst|gst|dcc)\b", re.I)


def tidy(s):
    t = re.sub(r"\s+", " ", s.replace("(cid:1)", " ")).strip()
    b = brand(t)
    if b:
        return b[0]
    t = re.sub(r"^EMI (?=\S)", "", re.sub(r"\s*(?:\+ \d+|Convert|(?:USD|SGD|EUR) [\d.,]+)$", "", t))   # HDFC marks: can be made an EMI, points earned
    m = re.fullmatch(r"\S+@\w+ (.*[A-Za-z]{3}.*)", t)            # shop@bank SHOP NAME
    t = m[1] if m else t
    t = re.sub(r"(?<=[a-z])(?:pune|mumbai|bangalore|bengaluru|gurgaon|gurugram)$|(?:[ ,]+| (?=PUNE))(?:pune|mumbai|bangalore|bengaluru|gurgaon|gurugram)$", "", t, flags=re.I)
    t = re.sub(r"^(?:UPI|POS|ECOM|PAYU|RAZORPAY|RAZ|RSP|PTM|PYU|CCA|CAS|IND)\s?[-*/]\s*", "", t, flags=re.I)
    t = re.sub(r"[-/ ]*\(?(?:ref|txn|utr)?[#: ]*\d{6,}\)?", " ", t, flags=re.I)
    t = re.sub(r"\s+(?:IN|IND|INDIA)$", "", re.sub(r"\s+", " ", t).strip(" -/*,."), flags=re.I)
    if t.upper() == t:
        t = " ".join(w if len(w) <= 3 and w not in ("THE", "AND", "PVT", "LTD") else w.capitalize() for w in t.split())
    return t or s.strip() or "No description"
