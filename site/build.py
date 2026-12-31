"""Builds the landing page's live demo from the app itself:  .venv/bin/python site/build.py   (run it after changing the app)"""
import datetime as dt, json, os, shutil, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
APP, OUT = os.path.join(HERE, "..", "carddocket"), os.path.join(HERE, "public", "demo")
sys.path.insert(0, APP)
import server

with tempfile.TemporaryDirectory() as d:
    app = server.App(d)
    state = app.get("/api/state")
    data = dict(state=state, activity=app.get("/api/activity"), bills={b["id"]: app.get(f"/api/bill/{b['id']}") for c in state["cards"] for b in c["bills"]})
    app.store.db.close()

FAKE = """<script>
/* No server here: the app's own page, with made-up cards kept in this tab. Dates move along with today. */
(()=>{const made=new Date('%sT00:00'),off=Math.round((new Date().setHours(0,0,0,0)-made)/864e5),two=n=>String(n).padStart(2,'0');
const D=JSON.parse(%s.replace(/"(\\d{4})-(\\d\\d)-(\\d\\d)(?=["T])/g,(_,y,m,d)=>{const t=new Date(y,m-1,+d+off);return `"${t.getFullYear()}-${two(t.getMonth()+1)}-${two(t.getDate())}`}));
let next=9e5;const today=()=>{const t=new Date();return `${t.getFullYear()}-${two(t.getMonth()+1)}-${two(t.getDate())}T12:00:00`},no=t=>{throw Error(t)};
function go(p,b){const S=D.state;if(!b)return p=='/api/state'?S:p=='/api/activity'?D.activity:D.bills[p.split('/').pop()]||no('No such bill');
if(p=='/api/sync')return{added:0,alerts:0};
if(p=='/api/group'){const all=[...D.activity.rows,...S.cards.flatMap(c=>[...c.inside,...c.since]),...Object.values(D.bills).flatMap(x=>x.inside)];all.forEach(t=>{if(t.merchant==b.name)t.group=b.group});return{}}
const m=p.match(/^\\/api\\/(cards|payments)\\/(\\d+)\\/(\\w+)$/);if(!m)no('Install CardDocket to do this with your own cards');const c=S.cards.find(c=>m[1]=='cards'?c.id==m[2]:c.payments.some(x=>x.id==m[2])),s=c?.statement;
if(m[3]=='pay'){if(!(b.amount>=100&&b.amount<=s.left))no(`Enter an amount from \\u20b91 to \\u20b9${(s.left/100).toLocaleString('en-IN')}`);const x={id:++next,kind:'bill',amount:b.amount,status:'started',at:today()};c.payments.unshift(x);c.pending=x;return{id:x.id,link:null,qr:null,vpa:c.vpa,amount:x.amount}}
if(m[3]=='finish'){const x=c.payments.find(x=>x.id==m[2]);x.status=b.status;c.pending=null;if(b.status=='paid')s.left-=x.amount;return{}}
if(m[3]=='elsewhere'){c.payments.unshift({id:++next,kind:'elsewhere',amount:b.amount||s.left,status:'paid',at:today()});s.left-=b.amount||s.left;return{}}
if(m[3]=='rename'){c.label=b.label;return{}}if(m[3]=='remove'){S.cards=S.cards.filter(x=>x!=c);return{}}no('Install CardDocket to do this with your own cards')}
window.fetch=async(p,o)=>{let ok=true,j;try{j=JSON.parse(JSON.stringify(go(p,o&&o.body?JSON.parse(o.body):null)))}catch(e){ok=false;j={error:e.message}}return{ok,json:async()=>j}}})();
</script>
"""

with open(os.path.join(APP, "index.html"), encoding="utf-8") as f:
    page = f.read()
raw = json.dumps(json.dumps(data, separators=(",", ":"))).replace("<", "\\u003c")
assert page.count("<script>") == 1
page = page.replace("<script>", FAKE % (dt.date.today().isoformat(), raw) + "<script>").replace('href="/logo.svg"', 'href="/icon.svg"').replace("url(/geist", "url(/demo/geist").replace("<title>", '<meta name="robots" content="noindex"><title>')
os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as f:
    f.write(page)
for n in ("geist-latin.woff2", "geist-latin-ext.woff2"):
    shutil.copy(os.path.join(APP, "static", n), OUT)
print("built", os.path.relpath(OUT), len(page) // 1024, "KB")
