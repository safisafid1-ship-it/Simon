import json
import logging
import queue
import re
import threading
import time
from datetime import datetime, timedelta

from .modems import make_modem
from .parser import dedupe_key, parse_balance, parse_number, parse_sms, sender_allowed
from .util import now_str, parse_date_flex

log = logging.getLogger("simmon.engine")


class Job:
    def __init__(self, fn, name):
        self.fn, self.name = fn, name
        self.done = threading.Event()
        self.result = self.error = None

    def wait(self, timeout=None):
        if not self.done.wait(timeout):
            raise TimeoutError(self.name)
        if self.error:
            raise self.error
        return self.result


class ModemWorker(threading.Thread):
    """خيط واحد لكل مودم: كل العمليات (SMS/USSD) تُنفَّذ بالدور في طابور واحد."""

    def __init__(self, modem):
        super().__init__(daemon=True, name="modem-" + modem.id)
        self.modem = modem
        self.q = queue.Queue()
        self.stop_flag = False

    def submit(self, fn, name="job"):
        j = Job(fn, name)
        self.q.put(j)
        return j

    def run(self):
        while not self.stop_flag:
            try:
                j = self.q.get(timeout=1)
            except queue.Empty:
                continue
            try:
                j.result = j.fn(self.modem)
            except Exception as e:  # noqa
                j.error = e
            finally:
                j.done.set()


class Engine:
    def __init__(self, cfg, db, alerts):
        self.cfg, self.db, self.alerts = cfg, db, alerts
        self.workers = {m["id"]: ModemWorker(make_modem(m)) for m in cfg.modems}
        self.modem_state = {mid: {"ok": None, "fails": 0, "alerted": False, "info": {}, "ts": None}
                            for mid in self.workers}
        self.pending = {}
        self.next_at = {}
        self.num_ok = set()          # شرائح تحقّقنا من رقمها في الاتصال الحالي
        self._apply_saved_numbers()
        self.stop_ev = threading.Event()
        self.sched = threading.Thread(target=self._loop, daemon=True, name="scheduler")

    # ------------------------------------------------------------ تشغيل
    def start(self):
        for w in self.workers.values():
            w.start()
        self.sched.start()

    def stop(self):
        self.stop_ev.set()
        for w in self.workers.values():
            w.stop_flag = True

    def reload(self):
        self.cfg.load()
        self._apply_saved_numbers()

    def _apply_saved_numbers(self):
        """الرقم المكتشف عبر USSD يتقدّم على الرقم المكتوب في sims.yaml."""
        for sim in self.cfg.sims:
            n = self.db.get_meta("number:" + sim.id)
            if n:
                sim.number = n

    def _sim(self, sim_id):
        sim = self.cfg.sim(sim_id)
        if not sim:
            raise ValueError("شريحة غير معروفة: %s" % sim_id)
        return sim

    def _worker(self, sim):
        w = self.workers.get(sim.modem)
        if not w:
            raise KeyError("SIM %s: modem '%s' غير معرّف في settings.yaml" % (sim.id, sim.modem))
        return w

    def _submit_once(self, key, worker, fn, name):
        j = self.pending.get(key)
        if j and not j.done.is_set():
            return j
        self.pending[key] = worker.submit(fn, name)
        return self.pending[key]

    # ------------------------------------------------------------ المجدول
    def _loop(self):
        while not self.stop_ev.is_set():
            try:
                self._tick()
            except Exception:
                log.exception("scheduler tick failed")
            self.stop_ev.wait(1)

    def _tick(self):
        now = time.time()
        for mid, w in self.workers.items():
            if now >= self.next_at.get(("hb", mid), 0):
                self.next_at[("hb", mid)] = now + (5 if self.cfg.fast else 60)
                self._submit_once(("hb", mid), w, lambda m, mid=mid: self._heartbeat(mid, m), "heartbeat")
        for sim in self.cfg.sims:
            if sim.modem not in self.workers:
                continue
            w = self.workers[sim.modem]
            poll = 2 if self.cfg.fast else float(sim.opt("sms_poll_sec"))
            chk = 8 if self.cfg.fast else float(sim.opt("check_interval_min")) * 60
            if (sim.id not in self.num_ok and self.modem_state[sim.modem]["ok"]
                    and sim.get("number_check.ussd") and now >= self.next_at.get(("num", sim.id), 0)):
                self.next_at[("num", sim.id)] = now + (5 if self.cfg.fast else 300)
                self._submit_once(("num", sim.id), w, lambda m, s=sim: self._safe(s, "number", self._detect_number, s, m), "number")
            if now >= self.next_at.get(("sms", sim.id), 0):
                self.next_at[("sms", sim.id)] = now + poll
                self._submit_once(("sms", sim.id), w, lambda m, s=sim: self._safe(s, "poll", self._poll_sms, s, m), "poll")
            if now >= self.next_at.get(("chk", sim.id), 0):
                self.next_at[("chk", sim.id)] = now + chk
                self._submit_once(("chk", sim.id), w, lambda m, s=sim: self._safe(s, "check", self._check, s, m, "schedule"), "check")
        self._maybe_daily_report()

    def _safe(self, sim, what, fn, *a):
        try:
            return fn(*a)
        except Exception as e:
            log.warning("%s %s failed: %s", sim.id, what, e)
            return None

    def _maybe_daily_report(self):
        rt = self.cfg.settings.get("report_time")
        if isinstance(rt, int) and rt:       # YAML يقرأ 23:55 بلا اقتباس كرقم (دقائق)
            rt = "%02d:%02d" % divmod(rt, 60)
        rt = str(rt or "").strip()
        if not re.fullmatch(r"\d{1,2}:\d{2}", rt):
            return
        rt = rt.zfill(5)
        n = datetime.now()
        if n.strftime("%H:%M") < rt:
            return
        today = n.strftime("%Y-%m-%d")
        if self.db.get_meta("last_report") == today:
            return
        self.db.set_meta("last_report", today)
        from .reports import daily_summary
        self.alerts.send(daily_summary(self.cfg, self.db, today), kind="daily_report", level="info")

    # ------------------------------------------------------------ حالة المودم
    def _heartbeat(self, mid, modem):
        st = self.modem_state[mid]
        try:
            info = modem.status()
            ok = True
        except Exception as e:
            info, ok = {"error": str(e)}, False
            try:
                modem.connect()
            except Exception:
                pass
        st.update(ok=ok, info=info, ts=now_str())
        if ok:
            if st["alerted"]:
                self.alerts.send("✅ المودم %s عاد للعمل" % mid, kind="modem_up", level="info")
            st["fails"], st["alerted"] = 0, False
        else:
            for sim in self.cfg.sims:           # انقطع الاتصال: نعيد كشف الرقم عند عودته
                if sim.modem == mid:
                    self.num_ok.discard(sim.id)
                    self.next_at[("num", sim.id)] = 0
            st["fails"] += 1
            if st["fails"] >= 3 and not st["alerted"]:
                st["alerted"] = True
                self.alerts.send("⚠️ المودم %s لا يستجيب: %s" % (mid, info.get("error")),
                                 kind="modem_down")

    # ------------------------------------------------------------ الرسائل
    def _poll_sms(self, sim, modem):
        new = 0
        for m in modem.read_sms():
            rid, h = self.db.add_raw(sim.id, m.ts, m.sender, m.body)
            if rid is None:  # محفوظة مسبقاً
                prev = self.db.raw_by_hash(h)
                if prev and prev["status"] == "error":
                    rid = prev["id"]  # فشل تحليلها سابقاً (مثلاً regex خاطئ): نعيد المحاولة ولا نحذفها
                else:
                    if sim.opt("delete_after_save"):
                        self._try_delete(modem, m)
                    continue
            if not sender_allowed(sim.profile, m.sender):   # ليست من مرسل المشغّل: تُحفظ فقط
                self.db.set_raw_status(rid, "ignored")
                if sim.opt("delete_after_save"):
                    self._try_delete(modem, m)
                continue
            try:
                parsed = parse_sms(sim.profile, m.sender, m.body)
                if parsed:
                    self.db.set_raw_status(rid, parsed["type"])
                    if self.db.add_tx(sim.id, m.ts, parsed, rid, dedupe_key(parsed, h)):
                        new += 1
                        self._notify_tx(sim, parsed)
            except Exception as ex:  # noqa
                # لا نحذف الرسالة من المودم ولا نضيّعها: تبقى بحالة error وتُعاد معالجتها بعد إصلاح الإعدادات
                self.db.set_raw_status(rid, "error")
                self.alerts.send("⚠️ تعذّر تحليل رسالة في %s (%s: %s). حُفظت ولم تُحذف." % (
                    sim.label, type(ex).__name__, ex), key="pe:" + sim.id, cooldown=3600,
                    sim_id=sim.id, kind="sms_parse_error")
                continue
            if sim.opt("delete_after_save"):
                self._try_delete(modem, m)
        return new

    @staticmethod
    def _try_delete(modem, m):
        try:
            modem.delete_sms(m.ref)
        except Exception as e:
            log.warning("delete sms failed: %s", e)

    def _notify_tx(self, sim, p):
        if p["type"] in (sim.opt("notify_on") or []):
            arrow = "⬇️" if p["direction"] == "in" else "⬆️" if p["direction"] == "out" else "ℹ️"
            self.alerts.send("%s %s (%s): %s %.0f DA %s" % (
                arrow, sim.label, sim.number, p["type"], p["amount"], p.get("counterparty") or ""),
                sim_id=sim.id, level="info", kind="tx")

    # ------------------------------------------------------------ USSD
    def _ussd(self, sim, modem, code, source):
        tries = 1 + int(sim.opt("ussd_retries", 0)) if source == "schedule" else 1
        last = None
        for i in range(tries):
            try:
                resp = modem.send_ussd(code)
                self.db.log_ussd(sim.id, code, resp, True, source)
                return resp
            except Exception as e:
                last = e
                self.db.log_ussd(sim.id, code, str(e), False, source)
                time.sleep(2)
        raise last

    # ------------------------------------------------------------ كشف رقم الشريحة
    def _detect_number(self, sim, modem):
        code = sim.get("number_check.ussd")
        resp = self._ussd(sim, modem, code, "number")
        n = parse_number(sim.profile, resp)
        if not n:
            self.alerts.send("❓ تعذّر استخراج رقم الشريحة %s من رد %s:\n%s" % (sim.label, code, (resp or "")[:300]),
                             key="np:" + sim.id, cooldown=6 * 3600, sim_id=sim.id, kind="number_parse_failed")
            return None
        sim.number = n
        self.db.set_meta("number:" + sim.id, n)
        self.num_ok.add(sim.id)
        return n

    # ------------------------------------------------------------ فحص الرصيد
    def _check(self, sim, modem, source="schedule"):
        self._poll_sms(sim, modem)  # أولاً: التقط كل العمليات الواردة
        code = sim.get("balance_check.ussd")
        if not code:
            raise ValueError("%s: balance_check.ussd غير معرّف" % sim.id)
        resp = self._ussd(sim, modem, code, source)
        res = parse_balance(sim.profile, resp)
        if not res:
            self.alerts.send("❓ تعذّر تحليل رد الرصيد للشريحة %s:\n%s" % (sim.label, resp[:300]),
                             key="bp:" + sim.id, cooldown=3600, sim_id=sim.id, kind="balance_parse_failed")
            raise ValueError("balance parse failed")
        return self._snapshot(sim, res, resp)

    def _snapshot(self, sim, res, raw):
        last = self.db.last_snapshot(sim.id)
        txs = self.db.unreconciled(sim.id)
        inflow = round(sum(t["amount"] for t in txs if t["direction"] == "in"), 2)
        outflow = round(sum(t["amount"] for t in txs if t["direction"] == "out"), 2)
        bal = res["total"]
        if last is None:
            start, inflow, outflow, undeclared, baseline = bal, 0.0, 0.0, 0.0, True
        else:
            start, baseline = last["balance"], False
            undeclared = round((bal - start) - (inflow - outflow), 2)
            if abs(undeclared) <= float(sim.opt("tolerance")):
                undeclared = 0.0
        snap = {"sim_id": sim.id, "ts": now_str(), "balance": bal, "components": res["components"],
                "raw": raw, "expiry": res["expiry"], "balance_start": start, "inflow": inflow,
                "outflow": outflow, "undeclared": undeclared, "baseline": baseline}
        sid = self.db.add_snapshot(snap)
        self.db.mark_reconciled([t["id"] for t in txs], sid)
        snap["id"] = sid
        self._alerts_after_snapshot(sim, snap)
        return snap

    def _alerts_after_snapshot(self, sim, s):
        mode = sim.opt("undeclared_alert")
        u = s["undeclared"]
        if (mode != "off" and abs(u) >= float(sim.opt("undeclared_alert_min"))
                and (mode == "both" or (mode == "positive" and u > 0) or (mode == "negative" and u < 0))):
            self.alerts.send("🚨 فرق غير مصرّح %+.0f DA في %s (%s)\nمن %.0f إلى %.0f | داخل +%.0f | خارج -%.0f" % (
                u, sim.label, sim.number, s["balance_start"], s["balance"], s["inflow"], s["outflow"]),
                sim_id=sim.id, kind="undeclared")
        low = float(sim.opt("low_balance_alert") or 0)
        if low and s["balance"] < low:
            self.alerts.send("🔔 رصيد منخفض في %s: %.0f DA" % (sim.label, s["balance"]),
                             key="low:" + sim.id, cooldown=6 * 3600, sim_id=sim.id, kind="low_balance")
        if s.get("expiry"):
            d = parse_date_flex(s["expiry"])
            if d and d - datetime.now() <= timedelta(days=int(sim.opt("expiry_warn_days"))):
                self.alerts.send("⏳ الرصيد/البونص في %s ينتهي في %s" % (sim.label, s["expiry"]),
                                 key="exp:" + sim.id, cooldown=24 * 3600, sim_id=sim.id, kind="expiry")

    # ------------------------------------------------------------ أوامر يدوية (من الويب)
    def check_now(self, sim_id, wait=120):
        sim = self._sim(sim_id)
        # طلبات الفحص المتزامنة تشترك بمهمة واحدة (لا نُغرق المودم بأكواد USSD)
        j = self._submit_once(("manual", sim.id), self._worker(sim),
                              lambda m: self._check(sim, m, "manual"), "manual-check")
        return j.wait(wait)

    def run_ussd(self, sim_id, code, wait=90):
        sim = self._sim(sim_id)
        if not re.fullmatch(r"[0-9*#]{2,60}", code or ""):
            raise ValueError("كود USSD غير صالح")

        def fn(m):
            r = self._ussd(sim, m, code, "manual")
            self._poll_sms(sim, m)
            return r
        return self._worker(sim).submit(fn, "manual-ussd").wait(wait)

    def run_action(self, sim_id, action, params):
        sim = self._sim(sim_id)
        tpl = (sim.get("actions") or {}).get(action)
        if not tpl:
            raise ValueError("الإجراء '%s' غير معرّف لهذه الشريحة" % action)
        for k, v in (params or {}).items():
            if not re.fullmatch(r"[0-9A-Za-z.]{1,30}", str(v)):
                raise ValueError("قيمة غير صالحة للمتغير %s" % k)
        try:
            code = tpl.format(**{k: str(v) for k, v in (params or {}).items()})
        except KeyError as e:
            raise ValueError("متغير ناقص: %s" % e)
        return {"code": code, "response": self.run_ussd(sim_id, code)}

    # ------------------------------------------------------------ لوحة المعلومات
    def overview(self):
        out = []
        for sim in self.cfg.sims:
            snap = self.db.last_snapshot(sim.id)
            ms = self.modem_state.get(sim.modem, {})
            out.append({
                "id": sim.id, "label": sim.label, "number": sim.number, "profile": sim.profile_name,
                "modem": sim.modem, "modem_ok": ms.get("ok"), "modem_info": ms.get("info"),
                "balance": snap["balance"] if snap else None,
                "components": json.loads(snap["components"]) if snap and snap["components"] else None,
                "last_check": snap["ts"] if snap else None,
                "expiry": snap["expiry"] if snap else None,
                "low_alert": sim.opt("low_balance_alert"),
                "actions": list((sim.get("actions") or {}).keys()),
            })
        return out
