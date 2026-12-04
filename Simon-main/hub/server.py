import hashlib
import hmac
import json
import logging
import re
import threading
import time
import uuid
from datetime import datetime, timedelta
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from simmon.reports import export_csv, export_xlsx
from simmon.security import HEADERS
from simmon.syncspec import TABLES
from simmon.webui import PAGE

log = logging.getLogger("hub")
ONLINE_SEC = 60          # أقدم من هذا = الحاسوب غير متصل
SESSION_SEC = 30 * 86400
CMD_TTL = 300            # أمر لم يُنفَّذ خلال 5 دقائق يُسقط
MAX_BODY = 8 * 1024 * 1024
MAX_ROWS = 2000

PAGE_REMOTE = PAGE.replace("const REMOTE=false;", "const REMOTE=true;", 1)
assert PAGE_REMOTE != PAGE, "webui.py: علامة REMOTE غير موجودة"

LOGIN_HTML = """<!doctype html>
<html lang="ar" dir="rtl" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#f5f6fb">
<title>SimMon — تسجيل الدخول</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Tajawal:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<style>
:root{
  --bg:#f5f6fb;--card:#fff;--tx:#171b35;--mu:#68708b;--bd:#e6e8f0;
  --pri:#5948d5;--pri-s:#f0edff;--ok:#19985d;--ok-s:#e9f8ef;
  --bad:#bd2835;--bad-s:#fff0f1;--shadow:0 18px 55px rgba(32,35,75,.09);
  color-scheme:light
}
@media(prefers-color-scheme:dark){
 :root:not([data-theme="light"]){--bg:#101426;--card:#191f35;--tx:#f1f2fb;--mu:#a4abc2;--bd:#2d3550;--pri:#9588ff;--pri-s:#2a264e;--ok:#5bd394;--ok-s:#173728;--bad:#ff858b;--bad-s:#3a2029;--shadow:0 18px 55px rgba(0,0,0,.25);color-scheme:dark}
}
:root[data-theme="dark"]{--bg:#101426;--card:#191f35;--tx:#f1f2fb;--mu:#a4abc2;--bd:#2d3550;--pri:#9588ff;--pri-s:#2a264e;--ok:#5bd394;--ok-s:#173728;--bad:#ff858b;--bad-s:#3a2029;--shadow:0 18px 55px rgba(0,0,0,.25);color-scheme:dark}
:root[data-theme="light"]{color-scheme:light}
*{box-sizing:border-box}
body{margin:0;min-height:100vh;background:var(--bg);color:var(--tx);font-family:Tajawal,system-ui,Tahoma,sans-serif;font-size:16px;line-height:1.55;-webkit-font-smoothing:antialiased}
button,input{font:inherit}
button:focus-visible,input:focus-visible,a:focus-visible{outline:3px solid color-mix(in srgb,var(--pri) 38%,transparent);outline-offset:3px}
.page{min-height:100vh;display:flex;flex-direction:column;padding:0 22px 20px}
.topbar{width:min(100%,1080px);margin:0 auto;display:flex;align-items:center;padding:20px 0}
.brand{display:flex;align-items:center;gap:10px;font-size:23px;font-weight:800;letter-spacing:-.5px}
.brand-mark{width:42px;height:42px;border-radius:13px;background:var(--pri-s);color:var(--pri);display:grid;place-items:center;font-size:29px}
.top-actions{margin-inline-start:auto;display:flex;align-items:center;gap:10px}
.secure{display:flex;align-items:center;gap:7px;color:var(--ok);font-size:13px;font-weight:700;background:var(--ok-s);padding:7px 11px;border-radius:99px}
.theme-btn{width:40px;height:40px;border:1px solid var(--bd);border-radius:12px;background:var(--card);color:var(--mu);cursor:pointer;font-size:19px}
.main{width:min(100%,980px);margin:auto;display:grid;grid-template-columns:1fr 1fr;align-items:stretch;gap:24px;padding:28px 0 44px}
.intro{border-radius:24px;padding:42px 38px;background:linear-gradient(145deg,var(--pri),#7568e8);color:white;position:relative;overflow:hidden;display:flex;flex-direction:column;justify-content:space-between;min-height:560px}
.intro:before,.intro:after{content:"";position:absolute;border:1px solid rgba(255,255,255,.13);border-radius:50%;pointer-events:none}
.intro:before{width:390px;height:390px;left:-160px;top:-140px}
.intro:after{width:260px;height:260px;left:-95px;top:-75px}
.intro-content{position:relative;z-index:1}
.eyebrow{display:inline-flex;align-items:center;gap:8px;background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.17);padding:7px 12px;border-radius:99px;font-size:13px;font-weight:600}
.intro h1{font-size:clamp(30px,4vw,43px);line-height:1.25;margin:25px 0 13px;font-weight:800;max-width:390px}
.intro p{margin:0;color:rgba(255,255,255,.82);font-size:16px;max-width:390px;line-height:1.9}
.visual{position:relative;z-index:1;margin:35px auto 0;width:min(100%,340px);height:185px;border:1px solid rgba(255,255,255,.2);border-radius:20px;background:rgba(255,255,255,.11);backdrop-filter:blur(8px);padding:17px;box-shadow:0 15px 35px rgba(35,25,110,.16)}
.visual-head{display:flex;align-items:center;justify-content:space-between;font-size:12px;color:rgba(255,255,255,.8)}
.visual-bars{height:105px;display:flex;align-items:end;gap:9px;padding:12px 5px 0}
.visual-bars i{display:block;flex:1;border-radius:6px 6px 3px 3px;background:rgba(255,255,255,.78)}
.visual-bars i:nth-child(1){height:35%}.visual-bars i:nth-child(2){height:52%}.visual-bars i:nth-child(3){height:43%}.visual-bars i:nth-child(4){height:72%}.visual-bars i:nth-child(5){height:58%}.visual-bars i:nth-child(6){height:88%}.visual-bars i:nth-child(7){height:68%}
.intro-foot{position:relative;z-index:1;color:rgba(255,255,255,.75);font-size:13px;margin-top:30px}
.login-card{background:var(--card);border:1px solid var(--bd);border-radius:24px;padding:38px 36px;box-shadow:var(--shadow);display:flex;flex-direction:column;justify-content:center}
.mobile-brand{display:none}
.form-head{margin-bottom:28px}
.form-head .tag{color:var(--pri);font-size:13px;font-weight:700;margin-bottom:7px}
.form-head h2{font-size:30px;line-height:1.3;margin:0 0 8px;font-weight:800}
.form-head p{color:var(--mu);font-size:14px;margin:0}
.field{margin-bottom:18px}
.field label{display:block;font-size:14px;font-weight:700;margin-bottom:8px}
.input-wrap{position:relative}
.input-wrap .field-icon{position:absolute;right:15px;top:50%;transform:translateY(-50%);color:var(--mu);font-size:18px;pointer-events:none}
input[type="text"],input[type="password"],input[type="tel"]{width:100%;height:53px;border:1px solid var(--bd);border-radius:13px;background:var(--bg);color:var(--tx);padding:0 45px 0 14px;outline:none;transition:border .2s,box-shadow .2s}
input::placeholder{color:color-mix(in srgb,var(--mu) 72%,transparent)}
input:focus{border-color:var(--pri);box-shadow:0 0 0 4px color-mix(in srgb,var(--pri) 12%,transparent)}
.password-toggle{position:absolute;left:10px;top:50%;transform:translateY(-50%);border:0;background:transparent;color:var(--mu);padding:7px;cursor:pointer;font-size:17px}
.options{display:flex;align-items:center;justify-content:space-between;gap:10px;margin:2px 0 23px;font-size:13px}
.remember{display:flex;align-items:center;gap:7px;color:var(--mu);cursor:pointer}
.remember input{accent-color:var(--pri);width:16px;height:16px;margin:0}
a{color:var(--pri);text-decoration:none;font-weight:700}
a:hover{text-decoration:underline}
.submit{width:100%;height:53px;border:0;border-radius:13px;background:var(--pri);color:#fff;font-weight:800;font-size:17px;cursor:pointer;box-shadow:0 5px 13px color-mix(in srgb,var(--pri) 22%,transparent);transition:transform .15s,filter .15s}
.submit:hover{filter:brightness(1.06);transform:translateY(-1px)}
.submit:disabled{opacity:.7;cursor:wait;transform:none}
.message{display:none;margin-top:14px;border-radius:11px;padding:10px 12px;font-size:13px}
.message.error{display:block;background:var(--bad-s);color:var(--bad)}
.message.success{display:block;background:var(--ok-s);color:var(--ok)}
.separator{display:flex;align-items:center;gap:12px;color:var(--mu);font-size:12px;margin:23px 0 18px}
.separator:before,.separator:after{content:"";height:1px;background:var(--bd);flex:1}
.help{text-align:center;color:var(--mu);font-size:13px}
.help a{white-space:nowrap}
.bottom-note{text-align:center;color:var(--mu);font-size:12px;margin-top:22px}
.footer{width:min(100%,1080px);margin:0 auto;color:var(--mu);font-size:12px;display:flex;justify-content:space-between;gap:15px;padding:10px 0}
@media(max-width:760px){
 .page{padding:0 15px 15px}.topbar{padding:13px 0}.brand{font-size:21px}.brand-mark{width:39px;height:39px}
 .main{grid-template-columns:1fr;width:min(100%,470px);padding:16px 0 25px;gap:0}
 .intro{display:none}.login-card{padding:30px 24px;border-radius:20px}
 .mobile-brand{display:flex;justify-content:center;align-items:center;gap:9px;margin-bottom:24px;color:var(--tx);font-size:20px;font-weight:800}
 .mobile-brand .brand-mark{width:38px;height:38px}
 .form-head h2{font-size:27px}
 .footer{justify-content:center;text-align:center}
 .footer span:first-child{display:none}
}
@media(max-width:380px){.login-card{padding:25px 18px}.secure{font-size:11px;padding:6px 8px}.form-head h2{font-size:25px}}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{transition:none!important}}
</style>
<script>try{var t=localStorage.getItem('sm-theme');if(t)document.documentElement.dataset.theme=t}catch(e){}</script>
</head>
<body>
<div class="page">
  <header class="topbar">
    <div class="brand"><span class="brand-mark" aria-hidden="true">♧</span><span>SimMon</span></div>
    <div class="top-actions">
      <span class="secure"><span>●</span> اتصال آمن</span>
      <button class="theme-btn" id="themeBtn" type="button" aria-label="تغيير المظهر" title="تغيير المظهر">◐</button>
    </div>
  </header>

  <main class="main">
    <section class="intro" aria-label="نبذة عن SimMon">
      <div class="intro-content">
        <span class="eyebrow">♧　مراقبة رصيدك بسهولة</span>
        <h1>كل شرائحك،<br>في مكان واحد.</h1>
        <p>تابع أرصدتك وعملياتك بوضوح، واكتشف التغييرات غير المتوقعة من لوحة تحكم واحدة.</p>
        <div class="visual" aria-hidden="true">
          <div class="visual-head"><span>ملخص الرصيد</span><span>● مباشر</span></div>
          <div class="visual-bars"><i></i><i></i><i></i><i></i><i></i><i></i><i></i></div>
        </div>
      </div>
      <div class="intro-foot">SimMon — متابعة أذكى لرصيد الهاتف</div>
    </section>

    <section class="login-card">
      <div class="mobile-brand"><span class="brand-mark" aria-hidden="true">♧</span><span>SimMon</span></div>
      <div class="form-head">
        <div class="tag">مرحباً بعودتك</div>
        <h2>تسجيل الدخول</h2>
        <p>أدخل كلمة المرور للمتابعة إلى لوحة التحكم.</p>
      </div>

      <form id="loginForm" method="post" action="/login">
        <div class="field">
          <label for="password">كلمة المرور</label>
          <div class="input-wrap">
            <span class="field-icon" aria-hidden="true">♧</span>
            <input id="password" name="password" type="password" placeholder="أدخل كلمة المرور" autocomplete="current-password" autofocus required>
            <button class="password-toggle" id="togglePassword" type="button" aria-label="إظهار كلمة المرور">◉</button>
          </div>
        </div>
        <button class="submit" id="submitBtn" type="submit">دخول إلى حسابي <span aria-hidden="true">←</span></button>
        __ERR__
      </form>

      <div class="separator">حماية حسابك</div>
      <div class="help">لا تشارك كلمة المرور مع أي شخص.</div>
      <div class="bottom-note">باستخدامك SimMon، أنت تحافظ على متابعة حسابك بشكل منظم وآمن.</div>
    </section>
  </main>

  <footer class="footer">
    <span>© 2026 SimMon</span>
    <span>جميع الحقوق محفوظة</span>
  </footer>
</div>
<script>
const $=id=>document.getElementById(id);
$('togglePassword').addEventListener('click',()=>{
  const f=$('password'),show=f.type==='password';
  f.type=show?'text':'password';
  $('togglePassword').setAttribute('aria-label',show?'إخفاء كلمة المرور':'إظهار كلمة المرور');
  $('togglePassword').textContent=show?'◎':'◉';
});
$('themeBtn').addEventListener('click',()=>{
  const r=document.documentElement,n=r.dataset.theme==='dark'?'light':'dark';
  r.dataset.theme=n;$('themeBtn').textContent=n==='dark'?'☀':'◐';
  try{localStorage.setItem('sm-theme',n)}catch(e){}
});
$('loginForm').addEventListener('submit',()=>{$('submitBtn').disabled=true});
</script>
</body>
</html>"""


class Hub:
    """حالة الموقع: الإعدادات + ما يُحفظ بالذاكرة فقط (آخر اتصال، الأوامر) كي لا يبقى قاعدة البيانات مستيقظة."""

    def __init__(self, db, agent_token, password, secret):
        self.db = db
        self.agent_token = agent_token
        self.password = password
        self.secret = secret.encode()
        self.lock = threading.Lock()
        self.last_seen = None
        self.inst = db.get_meta("last_inst")
        ov = db.get_meta("overview:" + self.inst) if self.inst else None
        self.overview = json.loads(ov) if ov else []
        self._ov_json = ov
        db.scope = self.inst
        self.cursor_cache = {}
        self.commands = {}
        self.fails = {}

    # ---- جلسات
    def make_cookie(self):
        exp = str(int(time.time()) + SESSION_SEC)
        sig = hmac.new(self.secret, exp.encode(), hashlib.sha256).hexdigest()
        return exp + "." + sig

    def valid_cookie(self, val):
        try:
            exp, sig = val.split(".", 1)
            good = hmac.new(self.secret, exp.encode(), hashlib.sha256).hexdigest()
            return hmac.compare_digest(sig, good) and int(exp) > time.time()
        except Exception:
            return False

    def throttled(self, ip):
        now = time.time()
        if len(self.fails) > 5000:   # لا تتضخم الذاكرة تحت هجوم من عناوين كثيرة
            self.fails = {k: v for k, v in self.fails.items() if v and now - v[-1] < 600}
        L = [t for t in self.fails.get(ip, []) if now - t < 600]
        if L:
            self.fails[ip] = L
        else:
            self.fails.pop(ip, None)
        return len(L) >= 8

    # ---- حالة الاتصال
    def online(self):
        return self.last_seen is not None and time.time() - self.last_seen < ONLINE_SEC

    def status(self):
        ago = None if self.last_seen is None else int(time.time() - self.last_seen)
        return {"online": self.online(), "seconds_ago": ago}

    # ---- أوامر
    def _gc(self):
        now = time.time()
        for k in [k for k, c in self.commands.items() if now - c["created"] > CMD_TTL]:
            del self.commands[k]

    def add_check(self, sim):
        if sim not in {s["id"] for s in self.overview}:
            raise ValueError("شريحة غير معروفة")
        with self.lock:
            self._gc()
            for c in self.commands.values():
                if c["sim"] == sim:
                    return c["id"]
            cid = uuid.uuid4().hex[:12]
            self.commands[cid] = {"id": cid, "kind": "check", "sim": sim, "status": "pending",
                                  "created": time.time()}
            return cid

    # ---- استقبال من الوكيل
    def push(self, b):
        inst = str(b.get("inst", ""))
        if not re.fullmatch(r"[0-9a-f]{8,32}", inst):
            raise ValueError("inst غير صالح")
        if self.inst and inst != self.inst and self.online():
            raise ValueError("الموقع مرتبط بحاسوب آخر متصل حالياً (موقع واحد لكل حاسوب)")
        tables = b.get("tables") or {}
        if not isinstance(tables, dict):
            raise ValueError("tables غير صالح")
        if inst not in self.cursor_cache:
            self.cursor_cache[inst] = self.db.cursors(inst)
        cur = self.cursor_cache[inst]
        for name, rows in tables.items():
            if name not in TABLES or not isinstance(rows, list) or len(rows) > MAX_ROWS:
                raise ValueError("جدول/صفوف غير صالحة: %s" % name)
            clean = [r for r in rows if isinstance(r, dict) and isinstance(r.get("id"), int)]
            if clean:
                self.db.upsert_many(inst, name, clean)
                cur[name] = max(cur.get(name, 0), max(r["id"] for r in clean))
        ov = b.get("overview")
        with self.lock:
            self.last_seen = time.time()
            if inst != self.inst:
                self.inst = inst
                self.db.scope = inst   # اللوحة تعرض بيانات الحاسوب الحالي فقط
                self.db.set_meta("last_inst", inst)
            if isinstance(ov, list):
                self.overview = ov
                js = json.dumps(ov, ensure_ascii=False, sort_keys=True)
                if js != self._ov_json:  # نكتب فقط عند التغيير
                    self._ov_json = js
                    self.db.set_meta("overview:" + inst, js)
            for r in b.get("results") or []:
                if isinstance(r, dict):
                    self.commands.pop(str(r.get("id")), None)
            self._gc()
            out = []
            for c in self.commands.values():
                if c["status"] == "pending":
                    c["status"] = "sent"
                    out.append({"id": c["id"], "kind": c["kind"], "sim": c["sim"]})
        return {"cursors": dict(cur), "commands": out}

    # ---- نظرة عامة للوحة
    def overview_for(self, date):
        online = self.online()
        out = []
        with self.lock:
            pend = {c["sim"] for c in self.commands.values()}
            ov = json.loads(json.dumps(self.overview))
        for s in ov:
            s["day"] = self.db.day_summary(s["id"], date)
            if not online:
                s["modem_ok"] = None
            s["pending_check"] = s["id"] in pend
            out.append(s)
        return out


def _lim(g, name, default, hi=5000):
    return max(1, min(int(g(name, default)), hi))


def make_server(hub, host="0.0.0.0", port=8000):
    db = hub.db

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        timeout = 60   # يحمي من اتصالات معلّقة (slowloris)

        def log_message(self, *a):
            pass

        # ---------- أدوات
        def _send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
            if isinstance(body, (dict, list)):
                body = json.dumps(body, ensure_ascii=False).encode("utf-8")
            elif isinstance(body, str):
                body = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in HEADERS.items():
                self.send_header(k, v)
            if self._https():
                self.send_header("Strict-Transport-Security", "max-age=31536000")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _redirect(self, to, extra=None):
            self._send(303, b"", "text/plain", dict({"Location": to}, **(extra or {})))

        def _ip(self):
            xff = self.headers.get("X-Forwarded-For")
            return xff.split(",")[-1].strip() if xff else self.client_address[0]

        def _https(self):
            return self.headers.get("X-Forwarded-Proto", "") == "https"

        def _read(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n < 0 or n > MAX_BODY:
                raise ValueError("الطلب كبير جداً")
            return self.rfile.read(n) if n else b""

        def _user_ok(self):
            c = SimpleCookie(self.headers.get("Cookie") or "")
            return "sm" in c and hub.valid_cookie(c["sm"].value)

        def _agent_ok(self):
            h = self.headers.get("Authorization") or ""
            given = h[7:] if h.startswith("Bearer ") else ""
            return hmac.compare_digest(given.encode(), hub.agent_token.encode())

        # ---------- توزيع
        def do_GET(self):
            self._dispatch("GET")

        def do_POST(self):
            self._dispatch("POST")

        def _dispatch(self, method):
            u = urlparse(self.path)
            qs = parse_qs(u.query)
            g = lambda k, d=None: (qs.get(k) or [d])[0]
            p = u.path
            try:
                if p == "/healthz":
                    return self._send(200, "ok", "text/plain")
                if p.startswith("/agent/"):
                    return self._agent(method, p)
                if p == "/login":
                    return self._login(method)
                if p == "/logout":
                    return self._redirect("/login", {"Set-Cookie": "sm=; Path=/; Max-Age=0"})
                if p == "/" and method == "GET":
                    if not self._user_ok():
                        return self._redirect("/login")
                    return self._send(200, PAGE_REMOTE, "text/html; charset=utf-8")
                if p.startswith("/api/"):
                    if not self._user_ok():
                        return self._send(401, {"error": "unauthorized"})
                    data = self._api(method, p, g)
                    if isinstance(data, tuple):
                        return self._send(200, data[0], data[1],
                                          {"Content-Disposition": 'attachment; filename="%s"' % data[2]})
                    return self._send(200, data)
                return self._send(404, {"error": "not found"})
            except (ValueError, KeyError) as e:
                return self._send(400, {"error": str(e)})
            except Exception:  # noqa
                log.exception("request failed: %s", p)
                return self._send(500, {"error": "internal error"})   # لا نكشف تفاصيل داخلية لموقع عام

        # ---------- دخول
        def _login(self, method):
            if method == "GET":
                return self._send(200, LOGIN_HTML.replace("__ERR__", ""), "text/html; charset=utf-8")
            ip = self._ip()
            if hub.throttled(ip):
                return self._send(429, LOGIN_HTML.replace("__ERR__", '<div class="message error">محاولات كثيرة، انتظر 10 دقائق</div>'),
                                  "text/html; charset=utf-8")
            form = parse_qs(self._read().decode("utf-8", "ignore"))
            given = (form.get("password") or [""])[0]
            if hmac.compare_digest(given.encode(), hub.password.encode()):
                ck = "sm=%s; Path=/; HttpOnly; SameSite=Lax; Max-Age=%d" % (hub.make_cookie(), SESSION_SEC)
                if self._https():
                    ck += "; Secure"
                return self._redirect("/", {"Set-Cookie": ck})
            hub.fails.setdefault(ip, []).append(time.time())
            return self._send(401, LOGIN_HTML.replace("__ERR__", '<div class="message error">كلمة السر خاطئة</div>'),
                              "text/html; charset=utf-8")

        # ---------- الوكيل (حاسوبك)
        def _agent(self, method, p):
            if not self._agent_ok():
                return self._send(401, {"error": "bad agent token"})
            if p == "/agent/ping":
                return self._send(200, {"ok": True})
            if p == "/agent/push" and method == "POST":
                return self._send(200, hub.push(json.loads(self._read() or b"{}")))
            return self._send(404, {"error": "not found"})

        # ---------- واجهة اللوحة (للقراءة + أمر الفحص)
        def _api(self, method, path, g):
            today = datetime.now().strftime("%Y-%m-%d")
            if method == "GET":
                if path == "/api/status":
                    return hub.status()
                if path == "/api/overview":
                    return hub.overview_for(g("date", today))
                if path == "/api/transactions":
                    return db.transactions(g("sim"), g("date"), _lim(g, "limit", 300))
                if path == "/api/snapshots":
                    return db.snapshots(g("sim"), g("date"), _lim(g, "limit", 100))
                if path == "/api/vault":
                    return db.vault(g("sim"), g("status"), g("q"), _lim(g, "limit", 200))
                if path == "/api/events":
                    return db.events(100)
                if path == "/api/series":
                    since = (datetime.now() - timedelta(days=_lim(g, "days", 7, 3650))).strftime("%Y-%m-%d")
                    return db.series(g("sim"), since)
                if path == "/api/export.csv":
                    return (export_csv(db, g("sim"), g("from"), g("to")), "text/csv", "simmon_%s.csv" % today)
                if path == "/api/export.xlsx":
                    try:
                        b = export_xlsx(db, g("sim"), g("from"), g("to"))
                    except ImportError:
                        raise ValueError("ثبّت openpyxl على الموقع لتصدير Excel")
                    return (b, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            "simmon_%s.xlsx" % today)
            else:
                # حماية CSRF: JSON فقط (النماذج الخارجية لا تستطيع إرسال هذا النوع)
                if not (self.headers.get("Content-Type") or "").startswith("application/json"):
                    raise ValueError("Content-Type must be application/json")
                b = json.loads(self._read() or b"{}")
                if path == "/api/check":
                    if not hub.online():
                        raise ValueError("الحاسوب غير متصل الآن")
                    return {"queued": True, "id": hub.add_check(str(b["sim"]))}
            return {"error": "not found"}

    return ThreadingHTTPServer((host, port), H)
