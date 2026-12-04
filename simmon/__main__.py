import argparse
import json
import logging
import os
import sys
import time

from .alerts import Alerts
from .config import Config
from .db import DB
from .engine import Engine
from .parser import parse_balance, parse_sms, sender_allowed
from .web import make_server


def build(args, simulate=False):
    cfg = Config(args.config)
    if simulate:
        cfg.fast = True
        ids = sorted({s.modem for s in cfg.sims})
        cfg.modems = [{"id": i, "type": "fake", "auto_events": True, "auto_every_sec": 6} for i in ids]
        cfg.settings["telegram"] = {}
        cfg.settings["sync"] = {}  # لا نلوّث الموقع الحقيقي ببيانات وهمية
        db_path = "data/simulate.db"
        if os.path.exists(db_path):
            os.remove(db_path)
    else:
        db_path = cfg.settings.get("database", "data/simmon.db")
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    db = DB(db_path)
    eng = Engine(cfg, db, Alerts(cfg, db))
    return cfg, db, eng


def serve(cfg, db, eng, seconds=None):
    srv = make_server(cfg, db, eng)
    syncer = None
    if (cfg.settings.get("sync") or {}).get("enabled"):
        from .sync import Syncer
        syncer = Syncer(cfg, db, eng)   # يرفع خطأً واضحاً قبل تشغيل أي شيء إن كانت الإعدادات ناقصة
    eng.start()
    if syncer:
        syncer.start()
    host, port = srv.server_address[:2]
    print("لوحة التحكم: http://%s:%s" % (host, port))
    if seconds:
        import threading
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        time.sleep(seconds)
        return
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        eng.stop()
        if syncer:
            syncer.stop()


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    ap = argparse.ArgumentParser(prog="simmon")
    ap.add_argument("--config", default="config")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("sync-check", help="اختبار الاتصال بموقعك")
    sub.add_parser("run", help="تشغيل النظام الحقيقي")
    sm = sub.add_parser("simulate", help="تشغيل تجريبي بمودم وهمي (بدون عتاد)")
    sm.add_argument("--seconds", type=int, help="شغّل N ثانية ثم اطبع الملخص واخرج")
    pa = sub.add_parser("parse", help="اختبار الـ regex على نص")
    pa.add_argument("--sim", required=True)
    pa.add_argument("--balance")
    pa.add_argument("--sms")
    pa.add_argument("--sender", default="")
    args = ap.parse_args()

    if args.cmd == "sync-check":
        from .sync import check_connection
        print(check_connection(Config(args.config)))
        return

    if args.cmd == "parse":
        cfg = Config(args.config)
        sim = cfg.sim(args.sim)
        if not sim:
            sys.exit("شريحة غير معروفة: " + args.sim)
        if args.sms and args.sender and not sender_allowed(sim.profile, args.sender):
            sys.exit("المرسل %r غير مسموح في allowed_senders: تُحفظ في الـ Vault ولا تُعتبر تعبئة" % args.sender)
        r = parse_balance(sim.profile, args.balance) if args.balance else parse_sms(sim.profile, args.sender, args.sms or "")
        print(json.dumps(r, ensure_ascii=False, indent=2) if r else "لا توجد مطابقة")
        return

    cfg, db, eng = build(args, simulate=args.cmd == "simulate")
    if args.cmd == "simulate":
        serve(cfg, db, eng, args.seconds)
        if args.seconds:
            from datetime import datetime
            from .reports import daily_summary
            print(daily_summary(cfg, db, datetime.now().strftime("%Y-%m-%d")))
            for s in db.snapshots(limit=50)[::-1]:
                print(s["ts"], "start=%s in=%s out=%s undeclared=%s end=%s" % (
                    s["balance_start"], s["inflow"], s["outflow"], s["undeclared"], s["balance"]))
    else:
        serve(cfg, db, eng)


if __name__ == "__main__":
    main()
