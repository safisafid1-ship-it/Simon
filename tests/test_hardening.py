"""اختبارات الإصلاحات الأمنية والموثوقية (مراجعة ما قبل الإطلاق)."""
import http.client, json, logging, os, shutil, sys, tempfile, threading, time, unittest
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from simmon.alerts import Alerts
from simmon.config import Config
from simmon.db import DB
from simmon.engine import Engine
from simmon.modems.serial_at import SerialATModem
from simmon.reports import export_csv, export_xlsx
from simmon.sync import Syncer
from simmon.web import make_server
from hub.store import HubDB
from hub.server import Hub

CFG = os.path.join(os.path.dirname(__file__), "..", "config")


def make(web=None, sync=None):
    cfg = Config(CFG)
    cfg.settings["telegram"] = {}
    if web is not None:
        cfg.settings["web"] = web
    if sync is not None:
        cfg.settings["sync"] = sync
    db = DB(os.path.join(tempfile.mkdtemp(), "t.db"))
    eng = Engine(cfg, db, Alerts(cfg, db))
    sim = cfg.sims[0]
    return cfg, db, eng, sim, eng.workers[sim.modem].modem


class WebSecurity(unittest.TestCase):
    def start(self, **web):
        cfg, db, eng, *_ = make(web={"host": "127.0.0.1", "port": 0, **web})
        srv = make_server(cfg, db, eng)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.shutdown)
        return srv.server_address[1]

    def call(self, port, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        c.request(method, path, body, headers or {})
        r = c.getresponse()
        out = (r.status, r.read(), dict(r.getheaders()))
        c.close()
        return out

    def test_full_mode_csrf_and_rebinding(self):
        port = self.start()
        st, _, h = self.call(port, "GET", "/")
        self.assertEqual(st, 200)
        self.assertIn("default-src 'none'", h["Content-Security-Policy"])
        self.assertEqual(self.call(port, "GET", "/api/overview", headers={"Host": "evil.example"})[0], 421)
        body = json.dumps({"sim": "sim1", "code": "*710#"})
        # صفحة ويب خارجية تحاول إرسال POST بلا preflight (text/plain)
        self.assertEqual(self.call(port, "POST", "/api/ussd", body, {"Content-Type": "text/plain"})[0], 415)
        # JSON لكن من Origin آخر
        hdr = {"Content-Type": "application/json", "Origin": "http://evil.example"}
        self.assertEqual(self.call(port, "POST", "/api/ussd", body, hdr)[0], 403)
        # من اللوحة نفسها: يُقبل (شريحة غير معروفة = 400 نظيف لا 500)
        ok = {"Content-Type": "application/json", "Origin": "http://127.0.0.1:%d" % port}
        st, b, _ = self.call(port, "POST", "/api/ussd", json.dumps({"sim": "nope", "code": "*1#"}), ok)
        self.assertEqual(st, 400)
        # جسم ليس كائناً
        self.assertEqual(self.call(port, "POST", "/api/ussd", "[1,2]", ok)[0], 400)
        # limit خارج المجال لا ينفجر
        self.assertEqual(self.call(port, "GET", "/api/transactions?limit=-1")[0], 200)

    def test_network_exposure_requires_token(self):
        cfg, db, eng, *_ = make(web={"host": "0.0.0.0", "port": 0})
        with self.assertRaises(ValueError):
            make_server(cfg, db, eng)

    def test_status_mode_exposes_nothing_else(self):
        port = self.start(mode="status")
        st, body, _ = self.call(port, "GET", "/")
        self.assertIn("النظام يعمل".encode(), body)
        self.assertEqual(self.call(port, "GET", "/api/status")[0], 200)
        for p in ("/api/overview", "/api/transactions", "/api/vault", "/api/export.csv"):
            self.assertEqual(self.call(port, "GET", p)[0], 404, p)
        hdr = {"Content-Type": "application/json"}
        self.assertEqual(self.call(port, "POST", "/api/ussd", "{}", hdr)[0], 404)
        self.assertEqual(self.call(port, "POST", "/api/reload", "{}", hdr)[0], 404)


class EngineRobustness(unittest.TestCase):
    def test_parse_failure_does_not_lose_message(self):
        cfg, db, eng, sim, modem = make()
        eng._check(sim, modem)
        good = list(sim.profile["sms_rules"])
        sim.profile["sms_rules"] = [{"type": "bad", "direction": "in", "match": "(unclosed"}]  # regex خاطئ
        modem.inject_recharge(300)
        eng._poll_sms(sim, modem)
        self.assertEqual(len(modem.inbox), 1, "الرسالة يجب ألا تُحذف من المودم")
        self.assertEqual(db.vault(sim.id)[0]["status"], "error")
        eng._poll_sms(sim, modem)                       # مرة أخرى: ما زالت محفوظة
        self.assertEqual(len(modem.inbox), 1)
        sim.profile["sms_rules"] = good                 # أصلح العميل الإعدادات
        eng._poll_sms(sim, modem)
        self.assertEqual(len(db.transactions(sim.id)), 1)
        self.assertEqual(len(modem.inbox), 0)
        self.assertEqual(db.vault(sim.id)[0]["status"], "recharge_in")
        s = eng._check(sim, modem)
        self.assertEqual((s["inflow"], s["undeclared"]), (300, 0))

    def test_unknown_sim_is_value_error(self):
        _, _, eng, *_ = make()
        for fn in (lambda: eng.check_now("nope"), lambda: eng.run_ussd("nope", "*1#"),
                   lambda: eng.run_action("nope", "transfer", {})):
            with self.assertRaises(ValueError):
                fn()

    def test_report_time_variants_do_not_crash(self):
        cfg, _, eng, *_ = make()
        for rt in (1435, "23:55", "9:05", "garbage", None, ""):
            cfg.settings["report_time"] = rt
            eng._maybe_daily_report()

    def test_bad_reload_keeps_previous_config(self):
        d = tempfile.mkdtemp()
        shutil.copytree(CFG, os.path.join(d, "config"))
        cfg = Config(os.path.join(d, "config"))
        before = [s.id for s in cfg.sims]
        with open(os.path.join(d, "config", "sims.yaml"), "w", encoding="utf-8") as f:
            f.write("sims:\n  - id: x\n    profile: does_not_exist\n    modem: modem1\n")
        with self.assertRaises(ValueError):
            cfg.load()
        self.assertEqual([s.id for s in cfg.sims], before)


class SyncAndAlerts(unittest.TestCase):
    def test_refuses_plain_http_remote(self):
        cfg, db, eng, *_ = make(sync={"enabled": True, "url": "http://example.com", "token": "t" * 30})
        with self.assertRaises(ValueError):
            Syncer(cfg, db, eng)
        cfg.settings["sync"]["allow_insecure"] = True
        Syncer(cfg, db, eng)

    def test_telegram_token_never_logged(self):
        with mock.patch("requests.post", side_effect=Exception(
                "HTTPSConnectionPool: url /botSECRET123TOKEN/sendMessage failed")):
            with self.assertLogs("simmon.alerts", "ERROR") as cm:
                Alerts._telegram("SECRET123TOKEN", [1], "x")
        self.assertNotIn("SECRET123TOKEN", "\n".join(cm.output))

    def test_telegram_does_not_block_caller(self):
        cfg, db, *_ = make()
        cfg.settings["telegram"] = {"token": "T", "chat_ids": [1, 2]}
        a = Alerts(cfg, db)
        with mock.patch("requests.post", side_effect=lambda *x, **k: time.sleep(2)):
            t0 = time.time()
            a.send("hello")
            self.assertLess(time.time() - t0, 0.5)


class Exports(unittest.TestCase):
    def test_formula_injection_neutralised(self):
        _, db, _, sim, _ = make()
        rid, _ = db.add_raw(sim.id, "2026-12-02 10:00:00", "700", "x")
        db.add_tx(sim.id, "2026-12-02 10:00:00", {"type": "recharge_in", "direction": "in", "amount": 5.0,
                  "counterparty": '=HYPERLINK("http://evil","x")', "op_id": "-1+2"}, rid, "d")
        self.assertIn(b"'=HYPERLINK", export_csv(db))
        import io, openpyxl
        ws = openpyxl.load_workbook(io.BytesIO(export_xlsx(db)))["Transactions"]
        vals = [c.value for c in ws[2]]
        self.assertTrue(any(isinstance(v, str) and v.startswith("'=HYPERLINK") for v in vals))
        self.assertTrue(all(c.data_type != "f" for c in ws[2]))


class FakeSerial:
    def __init__(self, script):
        self.script, self.buf, self.written = script, b"", []

    def reset_input_buffer(self):
        self.buf = b""

    def write(self, data):
        cmd = data.decode(errors="ignore").strip("\r\n\x1a ")
        self.written.append(cmd)
        self.buf += self.script(cmd)

    def read(self, n=1):
        if not self.buf:
            time.sleep(0.02)
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def close(self):
        pass


class SerialModem(unittest.TestCase):
    def modem(self, script):
        m = SerialATModem({"id": "m", "port": "FAKE"})
        m.ser = FakeSerial(script)
        return m

    def test_ussd_response_is_not_lost(self):
        def script(cmd):
            if cmd.startswith("AT+CUSD=1"):
                return b'\r\nOK\r\n\r\n+CUSD: 2,"Credit 380 DA. Bonus Gaming21110 DA",15\r\n'
            return b"\r\nOK\r\n"
        t0 = time.time()
        r = self.modem(script).send_ussd("*710#", timeout=5)
        self.assertEqual(r, "Credit 380 DA. Bonus Gaming21110 DA")
        self.assertLess(time.time() - t0, 3, "كان يتعلّق حتى المهلة ثم يفشل")

    def test_read_and_delete_sms(self):
        def script(cmd):
            if cmd.startswith("AT+CMGL"):
                return (b'\r\n+CMGL: 1,"REC READ","700",,"26/12/02,10:00:00+04"\r\n'
                        b'Vous avez recu 1000 DA de 0770123456. Operation 12345678.\r\n\r\nOK\r\n')
            return b"\r\nOK\r\n"
        m = self.modem(script)
        msgs = m.read_sms()
        self.assertEqual((msgs[0].ref, msgs[0].sender, msgs[0].ts), ("1", "700", "2026-12-02 10:00:00"))
        self.assertIn("recu 1000 DA", msgs[0].body)
        m.delete_sms("1")
        self.assertIn("AT+CMGD=1", m.ser.written)


class HubIsolation(unittest.TestCase):
    ROW = lambda self, amt: {"transactions": [{"id": 1, "sim_id": "sim1", "ts": "2026-12-02 10:00:00",
                                               "type": "recharge_in", "direction": "in", "amount": amt}]}

    def test_reinstall_does_not_mix_and_second_live_agent_rejected(self):
        hub = Hub(HubDB(path=os.path.join(tempfile.mkdtemp(), "h.db")), "a" * 32, "password123", "s")
        A, B = "a" * 16, "b" * 16
        hub.push({"inst": A, "tables": self.ROW(5.0), "overview": []})
        with self.assertRaises(ValueError):             # حاسوب ثانٍ بينما الأول متصل
            hub.push({"inst": B, "tables": self.ROW(7.0)})
        hub.last_seen = time.time() - 3600              # الأول توقف (أُعيد التثبيت مثلاً)
        hub.push({"inst": B, "tables": self.ROW(7.0), "overview": []})
        txs = hub.db.transactions("sim1")
        self.assertEqual([t["amount"] for t in txs], [7.0])   # لا اختلاط ببيانات التثبيت القديم
        self.assertEqual(len(hub.db.q("SELECT * FROM transactions")), 1)  # ملاحظة: q() مقيّد أيضاً
        self.assertEqual(hub.db.q("SELECT COUNT(*) AS n FROM meta")[0]["n"] >= 1, True)

    def test_throttle_memory_bounded(self):
        hub = Hub(HubDB(path=os.path.join(tempfile.mkdtemp(), "h.db")), "a" * 32, "password123", "s")
        for i in range(6000):
            hub.fails["10.0.%d.%d" % (i // 250, i % 250)] = [time.time() - 1000]
        hub.throttled("1.1.1.1")
        self.assertLess(len(hub.fails), 10)


if __name__ == "__main__":
    unittest.main()
