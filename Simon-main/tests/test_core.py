import os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from simmon.util import parse_amount
from simmon.gsm import pack7, unpack7, decode_ussd
from simmon.config import Config
from simmon.db import DB
from simmon.alerts import Alerts
from simmon.engine import Engine
from simmon.parser import parse_balance, parse_sms

CFG = os.path.join(os.path.dirname(__file__), "..", "config")


def make():
    cfg = Config(CFG)
    cfg.settings["telegram"] = {}
    db = DB(os.path.join(tempfile.mkdtemp(), "t.db"))
    eng = Engine(cfg, db, Alerts(cfg, db))
    sim = cfg.sims[0]
    w = eng.workers[sim.modem]
    w.start()
    modem = w.modem
    return cfg, db, eng, sim, modem


class T(unittest.TestCase):
    def test_amount(self):
        for s, v in [("380", 380), ("1.250,50", 1250.5), ("1,250.50", 1250.5), ("1 250", 1250),
                     ("1.250", 1250), ("12,5", 12.5), ("1250.00", 1250)]:
            self.assertEqual(parse_amount(s), v, s)

    def test_gsm7(self):
        t = "Credit 380 DA. Solde: 21110"
        self.assertEqual(unpack7(pack7(t)), t)
        self.assertEqual(decode_ussd(pack7(t), 15), t)
        self.assertEqual(decode_ussd("1234", 15), "1234")
        self.assertEqual(decode_ussd("0041004200430044", 72), "ABCD")

    def test_balance_from_screenshot(self):
        cfg, *_ = make()
        r = parse_balance(cfg.sims[0].profile,
                          "Crédit 380 DA. Bonus Gaming21110 DA valables au 24/12/26 + Bonus Data")
        self.assertEqual(r["total"], 21490)          # نفس رقم All TopUp في الصورة
        self.assertEqual(r["expiry"], "24/12/26")

    def test_sms_rules(self):
        cfg, *_ = make()
        p = parse_sms(cfg.sims[0].profile, "x", "Vous avez recu 1000 DA de 0770123456. Operation 12345678.")
        self.assertEqual((p["type"], p["amount"], p["op_id"]), ("recharge_in", 1000, "12345678"))
        self.assertIsNone(parse_sms(cfg.sims[0].profile, "x", "message promo"))

    def test_inheritance_and_override(self):
        cfg, *_ = make()
        self.assertEqual(cfg.profiles["mobilis"]["balance_check"]["ussd"], "*222#")
        self.assertIn("sms_rules", cfg.profiles["mobilis"])

    def test_reconciliation(self):
        cfg, db, eng, sim, modem = make()
        s0 = eng._check(sim, modem)                      # خط الأساس
        self.assertTrue(s0["baseline"])
        modem.inject_recharge(1000)
        s1 = eng._check(sim, modem)
        self.assertEqual((s1["inflow"], s1["undeclared"]), (1000, 0))
        modem.inject_deduction(50)                       # خصم بلا رسالة
        s2 = eng._check(sim, modem)
        self.assertEqual(s2["undeclared"], -50)
        r = eng.run_action(sim.id, "transfer", {"number": "0770000000", "amount": "100"})
        s3 = eng._check(sim, modem)   # قاعدة transfer_out معطّلة: يظهر كفرق غير مصرّح
        self.assertEqual((s3["outflow"], s3["undeclared"]), (0, -100))
        # لا تكرار عند إعادة القراءة
        before = len(db.transactions(sim.id))
        eng._poll_sms(sim, modem)
        self.assertEqual(len(db.transactions(sim.id)), before)
        d = db.day_summary(sim.id, s3["ts"][:10])
        self.assertAlmostEqual(d["start"] + d["inflow"] - d["outflow"] + d["undeclared"], d["end"])

    def test_sender_filter_and_vault(self):
        cfg, db, eng, sim, modem = make()
        eng._check(sim, modem)
        # نفس صيغة التعبئة لكن من مرسل غير مسموح: لا تُحتسب
        modem.inject_sms("0770999999", "Vous avez recu 5000 DA de 0770111111. Operation 999.")
        modem.inject_sms("700", "عرض ترويجي: اشحن واربح")          # من 700 لكن ليست تعبئة
        modem.inject_recharge(200)                                  # تعبئة حقيقية من 700
        s = eng._check(sim, modem)
        self.assertEqual((s["inflow"], s["undeclared"]), (200, 0))
        st = {m["body"][:12]: m["status"] for m in db.vault(sim.id)}
        self.assertEqual(sorted(m["status"] for m in db.vault(sim.id)), ["ignored", "recharge_in", "unmatched"])
        self.assertEqual(len(db.vault(sim.id, status="ignored")), 1)
        self.assertEqual(len(db.vault(sim.id, text="ترويجي")), 1)
        self.assertEqual(len(db.transactions(sim.id)), 1)

    def test_action_validation(self):
        cfg, db, eng, sim, modem = make()
        with self.assertRaises(ValueError):
            eng.run_action(sim.id, "transfer", {"number": "07*1#", "amount": "1"})
        with self.assertRaises(ValueError):
            eng.run_ussd(sim.id, "*1#;rm")


if __name__ == "__main__":
    unittest.main()
