"""A pretend Gmail (IMAP) with made-up bank mail and locked statement PDFs, so the whole path can be tested without anyone's mail."""
import datetime as dt, email.message, email.utils, io, os, re, socketserver, sys, threading, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "carddocket"))
USER, PASSWORD = "someone@gmail.com", "abcdabcdabcdabcd"
TODAY = dt.date.today()


def pdf(text, password):
    """A real PDF with these lines, locked the way banks do."""
    from pypdf import PdfReader, PdfWriter
    esc = lambda t: t.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")
    body = ("BT /F1 9 Tf 12 TL 30 800 Td " + " ".join(f"({esc(line)}) Tj T*" for line in text.split("\n")) + " ET").encode()
    objs = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>", b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
            b"<</Length %d>>stream\n%s\nendstream" % (len(body), body), b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    out, at = b"%PDF-1.4\n", []
    for n, o in enumerate(objs, 1):
        at.append(len(out))
        out += b"%d 0 obj%s\nendobj\n" % (n, o)
    start = len(out)
    out += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % a for a in at) + b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % start
    w, f = PdfWriter(clone_from=PdfReader(io.BytesIO(out))), io.BytesIO()
    if password:
        w.encrypt(password, algorithm="AES-256")
    w.write(f)
    return f.getvalue()


def hdfc(last4, total, made=5):
    day, f = TODAY - dt.timedelta(made), "%d %b, %Y"
    return f"""Credit Card No. 111111XXXXXX{last4}
Statement Date {day.strftime(f)}
PREVIOUS STATEMENT DUES FINANCE CHARGES TOTAL AMOUNT DUE
RECEIVED (Current Billing Cycle)
x C{total}.00
C1,000.00 C1,000.00 + C{total}.00 + C0.00 =
MINIMUM DUE DUE DATE
C200.00 {(day + dt.timedelta(20)).strftime(f)}
DATE & TIME TRANSACTION DESCRIPTION AMOUNT PI
{(day - dt.timedelta(9)).strftime('%d/%m/%Y')}| 10:11 EXAMPLE CAFE C {total}.00 l
{(day - dt.timedelta(8)).strftime('%d/%m/%Y')}| 00:00 PAYMENT + C 1,000.00 l"""


def mail(sender, subject, text, signed=None, files=(), days=1):
    m = email.message.EmailMessage()
    d = signed or sender.split("@")[1]
    m["From"], m["Subject"], m["Date"] = sender, subject, email.utils.formatdate(time.time() - days * 86400)
    m.set_content("Please see the HTML part")
    m.add_alternative(f"<html><style>p{{color:red}}</style><p>{text}</p></html>", subtype="html")
    for n, x in enumerate(files):
        m.add_attachment(x, maintype="application", subtype="octet-stream", filename=f"Statement_{n}.PDF")
    top = f"Delivered-To: {USER}\r\nAuthentication-Results: mx.google.com;\r\n       dkim=pass header.i=@{d} header.s=x header.b=abc;\r\n       spf=pass smtp.mailfrom={d}\r\n"
    return top.encode() + m.as_bytes(), days, "statement" if files else "alert"


def mailbox():
    f = lambda days: (TODAY - dt.timedelta(days))
    spend = lambda l4, amount, who, days: mail("alerts@hdfcbank.bank.in", "A payment was made using your Credit Card",
        f"We would like to inform you that Rs. {amount} has been debited from your HDFC Bank Credit Card ending {l4} towards {who} on {f(days).strftime('%d %b, %Y')} at 10:11:12 . To check", days=days)
    bill = lambda name, l4, total, key: mail("emailstatements.cards@hdfcbank.bank.in", f"Your HDFC Bank - {name} HDFC Bank Credit Card Statement - {f(5).strftime('%B-%Y')}", "Attached", files=[pdf(hdfc(l4, total), key)], days=5)
    return [bill("Millennia", "1111", 700, "ASHA0407"), bill("Regalia Gold", "2222", 900, "ASHA2222"), bill("Infinia", "3333", 400, "something else"),
            spend("1111", "250.00", "EXAMPLE COFFEE", 1), spend("2222", "99.00", "EXAMPLE SHOP", 2),
            mail("credit_cards@icici.bank.in", "Transaction alert for your ICICI Bank Credit Card",
                 f"Your ICICI Bank Credit Card XX4444 has been used for a transaction of INR 2,000.00 on {f(1).strftime('%b %d, %Y')} at 01:02:03. Info: EXAMPLE STORE. The Available Credit Limit on your card is INR 98,000.00"),
            mail("alerts@hdfcbank.bank.in", "A payment was made using your Credit Card",   # forged: signed by somebody else
                 f"Rs. 9999.00 has been debited from your HDFC Bank Credit Card ending 1111 towards THIEF on {f(1).strftime('%d %b, %Y')} at 10:11:12 .", signed="evil.example")]


class Handler(socketserver.StreamRequestHandler):
    def say(self, *lines):
        for x in lines:
            self.wfile.write((x if isinstance(x, bytes) else x.encode()) + b"\r\n")

    def handle(self):
        s = self.server
        self.say("* OK Gimap ready")
        for raw in self.rfile:
            line = raw.decode().strip()
            tag, _, cmd = line.partition(" ")
            m = re.search(r"\{(\d+)\}$", cmd)
            literal = ""
            if m:
                self.say("+ go ahead")
                literal = self.rfile.read(int(m[1])).decode()
                self.rfile.readline()
            s.seen.append(cmd.split(" ")[0] if not cmd.upper().startswith("UID") else " ".join(cmd.split(" ")[:2]))
            up = cmd.upper()
            if up.startswith("CAPABILITY"):
                self.say("* CAPABILITY IMAP4rev1 X-GM-EXT-1", f"{tag} OK done")
            elif up.startswith("LOGIN"):
                ok = USER in cmd and PASSWORD in cmd
                self.say(f"{tag} OK in" if ok else f"{tag} NO [AUTHENTICATIONFAILED] Invalid credentials (Failure)")
            elif up.startswith("LIST"):
                self.say('* LIST (\\HasNoChildren) "/" "INBOX"', '* LIST (\\All \\HasNoChildren) "/" "[Gmail]/Alle Nachrichten"', f"{tag} OK done")
            elif up.startswith("EXAMINE"):
                s.box = cmd
                self.say(f"* {len(s.mails)} EXISTS", f"{tag} OK [READ-ONLY] done")
            elif up.startswith("UID SEARCH"):
                s.queries.append(literal)
                days, kind = int(re.search(r"newer_than:(\d+)d", literal)[1]), "statement" if "filename:pdf" in literal else "alert"
                self.say("* SEARCH " + " ".join(str(n + 1) for n, (_, d, k) in enumerate(s.mails) if k == kind and d <= days), f"{tag} OK done")
            elif "X-GM-MSGID" in up:
                self.say(*(f"* {u} FETCH (X-GM-MSGID {1000 + int(u)} UID {u})" for u in cmd.split(" ")[2].split(",")), f"{tag} OK done")
            elif up.startswith("UID FETCH"):
                u = int(cmd.split(" ")[2])
                time.sleep(s.slow)
                body, days, _ = s.mails[u - 1]
                when = (dt.datetime.now() - dt.timedelta(days)).strftime("%d-%b-%Y %H:%M:%S +0530")
                self.say(f'* {u} FETCH (UID {u} INTERNALDATE "{when}" BODY[] {{{len(body)}}}'.encode())
                self.wfile.write(body)
                self.say(")", f"{tag} OK done")
            elif up.startswith("LOGOUT"):
                self.say("* BYE", f"{tag} OK bye")
                return
            else:
                self.say(f"{tag} BAD not here")


class Gmail(socketserver.ThreadingTCPServer):
    daemon_threads = allow_reuse_address = True

    def __init__(self, mails=None, slow=0):
        super().__init__(("127.0.0.1", 0), Handler)
        self.mails, self.slow, self.seen, self.queries, self.box = mails if mails is not None else mailbox(), slow, [], [], ""
        threading.Thread(target=self.serve_forever, kwargs=dict(poll_interval=.02), daemon=True).start()

    def connect(self):
        import imaplib
        return imaplib.IMAP4("127.0.0.1", self.server_address[1], timeout=10)


if __name__ == "__main__":   # python tests/fake.py PORT   the real app against this pretend mailbox, to click through the setup
    import tempfile
    os.environ["CARDDOCKET_DATA"], os.environ["CARDDOCKET_PORT"] = tempfile.mkdtemp(prefix="carddocket-try-"), sys.argv[1]
    import mail as real, server
    g = Gmail(slow=.4)
    real.server = g.connect
    server.main(["--no-browser"])
