import hmac
import json
import os
import logging
import re
import threading
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .parser import parse_balance, parse_sms, sender_allowed
from .reports import daily_summary, export_csv, export_xlsx
from .security import HEADERS, LOOPBACK, host_ok, origin_ok
from .statuspage import STATUS_PAGE
from .webui import PAGE

log = logging.getLogger("simmon.web")
MAX_BODY = 1_000_000


def make_server(cfg, db, engine):
    web = cfg.settings.get("web") or {}
    token = str(web.get("token") or "")
    status_only = str(web.get("mode") or "full") == "status"  # status = صفحة حالة فقط، بلا أدوات ولا بيانات
    bind = str(web.get("host", "127.0.0.1"))
    loopback = bind in LOOPBACK
    if not loopback and not token and not status_only:
        raise ValueError("web.host=%s يفتح اللوحة (USSD والتحويلات) للشبكة: اضبط web.token أولاً" % bind)
    allowed_hosts = set(LOOPBACK) | {str(h).lower() for h in (web.get("allowed_hosts") or [])}

    def lim(g, name, default, hi):
        return max(1, min(int(g(name, default)), hi))

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        timeout = 60   # لا تبقى اتصالات خاملة/معلّقة للأبد

        def log_message(self, *a):
            pass

        # ---------- helpers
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
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _authed(self, qs):
            if not token:
                return True
            given = self.headers.get("X-Token") or (qs.get("token") or [""])[0]
            return hmac.compare_digest(given.encode("utf-8"), token.encode("utf-8"))

        def _body(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n < 0 or n > MAX_BODY:
                raise ValueError("حجم الطلب غير صالح")
            d = json.loads(self.rfile.read(n) or b"{}") if n else {}
            if not isinstance(d, dict):
                raise ValueError("JSON object مطلوب")
            return d

        def _dispatch(self, method):
            u = urlparse(self.path)
            qs = parse_qs(u.query)
            g = lambda k, d=None: (qs.get(k) or [d])[0]
            # حماية DNS-rebinding: لوحة محلية لا تقبل إلا Host محلياً معروفاً
            if loopback and not host_ok(self.headers.get("Host"), allowed_hosts):
                return self._send(421, {"error": "host not allowed"})
            # حماية CSRF: أي صفحة ويب خارجية لا تستطيع إرسال JSON مع Origin مختلف
            if method == "POST":
                ct = (self.headers.get("Content-Type") or "").lower()
                if not ct.startswith("application/json"):
                    return self._send(415, {"error": "Content-Type must be application/json"})
                if not origin_ok(self.headers.get("Origin"), self.headers.get("Host")):
                    return self._send(403, {"error": "cross-origin request refused"})
            if method == "GET" and u.path == "/":
                return self._send(200, STATUS_PAGE if status_only else PAGE, "text/html; charset=utf-8")
            if status_only and u.path != "/api/status":
                return self._send(404, {"error": "not found"})
            if not u.path.startswith("/api/"):
                return self._send(404, {"error": "not found"})
            if not self._authed(qs):
                return self._send(401, {"error": "unauthorized"})
            try:
                data = self._route(method, u.path, g)
            except (ValueError, KeyError) as e:
                return self._send(400, {"error": str(e)})
            except TimeoutError:
                return self._send(504, {"error": "المودم لم يرد في الوقت المحدد"})
            except Exception as e:  # noqa
                log.exception("request failed: %s", u.path)
                return self._send(500, {"error": "%s: %s" % (type(e).__name__, e)})
            if isinstance(data, tuple):  # (bytes, ctype, filename)
                return self._send(200, data[0], data[1],
                                  {"Content-Disposition": 'attachment; filename="%s"' % data[2]})
            self._send(200, data)

        def do_GET(self):
            self._dispatch("GET")

        def do_POST(self):
            self._dispatch("POST")

        # ---------- routes
        def _route(self, method, path, g):
            today = datetime.now().strftime("%Y-%m-%d")
            if method == "GET":
                if path == "/api/status":
                    return {"running": True, "sims": [
                        {"label": x["label"], "number": x["number"], "modem_ok": x["modem_ok"]}
                        for x in engine.overview()]}
                if path == "/api/overview":
                    date = g("date", today)
                    ov = engine.overview()
                    for s in ov:
                        s["day"] = db.day_summary(s["id"], date)
                    return ov
                if path == "/api/transactions":
                    return db.transactions(g("sim"), g("date"), lim(g, "limit", 300, 5000))
                if path == "/api/snapshots":
                    return db.snapshots(g("sim"), g("date"), lim(g, "limit", 100, 5000))
                if path == "/api/vault":
                    return db.vault(g("sim"), g("status"), g("q"), lim(g, "limit", 200, 5000))
                if path == "/api/unparsed":
                    return db.unparsed(g("sim"), 100)
                if path == "/api/events":
                    return db.events(100)
                if path == "/api/ussd_log":
                    return db.ussd_log(g("sim"), 50)
                if path == "/api/series":
                    since = (datetime.now() - timedelta(days=lim(g, "days", 7, 3650))).strftime("%Y-%m-%d")
                    return db.series(g("sim"), since)
                if path == "/api/report":
                    return {"text": daily_summary(cfg, db, g("date", today))}
                if path == "/api/profiles":
                    return list(cfg.profiles)
                if path == "/api/export.xlsx":
                    b = export_xlsx(db, g("sim"), g("from"), g("to"))
                    return (b, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            "simmon_%s.xlsx" % today)
                if path == "/api/export.csv":
                    return (export_csv(db, g("sim"), g("from"), g("to")), "text/csv", "simmon_%s.csv" % today)
            else:
                b = self._body()
                if path == "/api/check":
                    return engine.check_now(b["sim"])
                if path == "/api/ussd":
                    return {"response": engine.run_ussd(b["sim"], b["code"])}
                if path == "/api/action":
                    return engine.run_action(b["sim"], b["action"], b.get("params") or {})
                if path == "/api/reload":
                    engine.reload()
                    return {"ok": True, "sims": len(cfg.sims)}
                if path == "/api/test-parse":
                    sim = cfg.sim(b["sim"])
                    if not sim:
                        raise ValueError("شريحة غير معروفة")
                    if b.get("kind") == "balance":
                        return {"result": parse_balance(sim.profile, b.get("text", ""))}
                    sd = b.get("sender", "")
                    if sd and not sender_allowed(sim.profile, sd):
                        return {"result": None, "note": "المرسل '%s' غير مسموح: ستُحفظ في الـ Vault فقط" % sd}
                    return {"result": parse_sms(sim.profile, sd, b.get("text", ""))}
            return {"error": "not found"}

    class _Server(ThreadingHTTPServer):
        daemon_threads = True

        def server_bind(self):
            # HTTPServer.server_bind يستدعي socket.getfqdn (بحث DNS عكسي) وقد يعلّق دقائق على Windows
            import socketserver
            socketserver.TCPServer.server_bind(self)
            self.server_name, self.server_port = self.server_address[:2]
    return _Server((web.get("host", "127.0.0.1"), int(os.environ.get("SIMMON_PORT") or web.get("port", 8080))), H)


def serve_background(server):
    t = threading.Thread(target=server.serve_forever, daemon=True, name="web")
    t.start()
    return t
