import json, os, sys, tempfile, threading, time, unittest, urllib.request, urllib.parse
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from simmon.config import Config
from simmon.db import DB
from simmon.alerts import Alerts
from simmon.engine import Engine
from simmon.sync import Syncer
from hub.store import HubDB
from hub.server import Hub, make_server

CFG = os.path.join(os.path.dirname(__file__), "..", "config")
AGENT, PW = "a" * 32, "password123"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


class HubTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = tempfile.mkdtemp()
        cls.hub = Hub(HubDB(path=os.path.join(d, "hub.db")), AGENT, PW, "s")
        cls.srv = make_server(cls.hub, "127.0.0.1", 0)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:%d" % cls.srv.server_address[1]
        cls.opener = urllib.request.build_opener(NoRedirect)
        cfg = Config(CFG)
        cfg.settings["telegram"] = {}
        cfg.settings["sync"] = {"enabled": True, "url": cls.base, "token": AGENT, "interval_sec": 1,
                                "send_sms_bodies": False}
        cls.db = DB(os.path.join(d, "local.db"))
        cls.eng = Engine(cfg, cls.db, Alerts(cfg, cls.db))
        cls.eng.workers[cfg.sims[0].modem].start()
        cls.sim = cfg.sims[0]
        cls.sync = Syncer(cfg, cls.db, cls.eng)

    def req(self, path, body=None, cookie=None, headers=None):
        h = dict(headers or {})
        if cookie:
            h["Cookie"] = cookie
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            h.setdefault("Content-Type", "application/json")
        r = urllib.request.Request(self.base + path, data=data, headers=h)
        try:
            resp = self.opener.open(r)
            return resp.status, resp.read(), resp.headers
        except urllib.error.HTTPError as e:
            return e.code, e.read(), e.headers

    def login(self):
        data = urllib.parse.urlencode({"password": PW}).encode()
        r = urllib.request.Request(self.base + "/login", data=data)
        try:
            self.opener.open(r)
        except urllib.error.HTTPError as e:
            return e.headers["Set-Cookie"].split(";")[0]

    def test_flow(self):
        # بلا دخول: مرفوض
        self.assertEqual(self.req("/api/overview")[0], 401)
        self.assertEqual(self.req("/")[0], 303)
        self.assertEqual(self.req("/agent/ping")[0], 401)
        ck = self.login()
        self.assertTrue(ck.startswith("sm="))
        # بيانات محلية
        rid, _ = self.db.add_raw(self.sim.id, "2026-12-02 10:00:00", "700", "سري 123")
        self.db.set_raw_status(rid, "recharge_in")
        self.db.add_tx(self.sim.id, "2026-12-02 10:00:00",
                       {"type": "recharge_in", "direction": "in", "amount": 500.0}, rid, "d1")
        self.db.add_event(self.sim.id, "info", "test", "hello")
        self.sync.push_once()          # يجلب المؤشرات
        self.sync.push_once()          # يرفع الصفوف
        st, body, _ = self.req("/api/transactions?sim=" + self.sim.id, cookie=ck)
        txs = json.loads(body)
        self.assertEqual(st, 200)
        self.assertEqual(txs[0]["amount"], 500.0)
        vault = json.loads(self.req("/api/vault", cookie=ck)[1])
        self.assertEqual(vault[0]["body"], "[محجوب]")       # send_sms_bodies=false
        self.assertEqual(vault[0]["status"], "recharge_in")
        self.assertTrue(json.loads(self.req("/api/status", cookie=ck)[1])["online"])
        # إعادة الرفع لا تكرّر
        self.sync.push_once()
        self.assertEqual(len(json.loads(self.req("/api/transactions", cookie=ck)[1])), 1)
        # أمر فحص من الموقع
        self.assertEqual(self.req("/api/check", {"sim": self.sim.id}, ck, {"Content-Type": "text/plain"})[0], 400)
        st, body, _ = self.req("/api/check", {"sim": self.sim.id}, ck)
        self.assertTrue(json.loads(body)["queued"])
        ov = json.loads(self.req("/api/overview", cookie=ck)[1])
        self.assertTrue(ov[0]["pending_check"])
        self.sync.push_once()          # يستلم الأمر وينفذه بخيط
        for _ in range(100):
            if self.db.last_snapshot(self.sim.id):
                break
            time.sleep(0.1)
        time.sleep(0.3)
        self.sync.push_once()          # يرسل النتيجة
        self.sync.push_once()          # يرفع اللقطة
        snaps = json.loads(self.req("/api/snapshots?sim=" + self.sim.id, cookie=ck)[1])
        self.assertEqual(len(snaps), 1)
        ov = json.loads(self.req("/api/overview", cookie=ck)[1])
        self.assertFalse(ov[0]["pending_check"])
        self.assertIsNotNone(ov[0]["balance"])
        # كلمة سر خاطئة
        bad = urllib.request.Request(self.base + "/login", data=b"password=x")
        with self.assertRaises(urllib.error.HTTPError) as c:
            self.opener.open(bad)
        self.assertEqual(c.exception.code, 401)
        # إعادة بناء الموقع من الصفر: الوكيل يعيد رفع كل شيء
        self.hub.db.x("DELETE FROM transactions")
        self.hub.cursor_cache.clear()
        self.sync.cursors = None
        self.sync.push_once(); self.sync.push_once()
        self.assertEqual(len(json.loads(self.req("/api/transactions", cookie=ck)[1])), 1)


if __name__ == "__main__":
    unittest.main()
