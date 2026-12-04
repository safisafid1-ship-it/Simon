"""وكيل المزامنة: يعمل على حاسوبك ويرفع البيانات إلى موقعك (اتصال خارجي فقط، بدون فتح منافذ)."""
import json
import logging
import os
import threading
import uuid

import requests

from .syncspec import OVERLAP, TABLES

log = logging.getLogger("simmon.sync")


def sync_conf(cfg):
    s = cfg.settings.get("sync") or {}
    url = str(s.get("url") or "").rstrip("/")
    token = os.environ.get("SIMMON_SYNC_TOKEN") or str(s.get("token") or "")
    return s, url, token


def check_connection(cfg):
    """اختبار سريع للرابط والتوكن."""
    _, url, token = sync_conf(cfg)
    if not url or not token:
        return "sync.url و sync.token غير مضبوطين في settings.yaml"
    try:
        r = requests.get(url + "/agent/ping", headers={"Authorization": "Bearer " + token}, timeout=20)
    except Exception as e:
        return "تعذّر الوصول إلى %s: %s" % (url, e)
    if r.status_code == 401:
        return "الموقع رفض التوكن (AGENT_TOKEN مختلف)"
    return "✅ الاتصال سليم" if r.ok else "رد غير متوقع: HTTP %s" % r.status_code


class Syncer(threading.Thread):
    def __init__(self, cfg, db, eng):
        super().__init__(daemon=True, name="sync")
        s, self.url, self.token = sync_conf(cfg)
        if not self.url or not self.token:
            raise ValueError("sync.url و sync.token مطلوبان (أو متغير SIMMON_SYNC_TOKEN)")
        local = self.url.startswith(("http://localhost", "http://127.0.0.1", "http://[::1]"))
        if not self.url.startswith("https://") and not local:
            if not s.get("allow_insecure"):
                raise ValueError("sync.url يجب أن يبدأ بـ https:// (التوكن والبيانات المالية لا تُرسل دون تشفير). "
                                 "للتجربة فقط: sync.allow_insecure: true")
            log.warning("الرابط ليس https: التوكن والبيانات تمر دون تشفير!")
        self.cfg, self.db, self.eng = cfg, db, eng
        self.interval = float(s.get("interval_sec", 10))
        self.batch = int(s.get("batch", 500))
        self.send_bodies = bool(s.get("send_sms_bodies", True))
        self.allowed = set(s.get("remote_commands") or ["check"])
        self.inst = db.get_meta("instance_id")
        if not self.inst:
            self.inst = uuid.uuid4().hex[:16]
            db.set_meta("instance_id", self.inst)
        self.http = requests.Session()
        self.http.headers["Authorization"] = "Bearer " + self.token
        self.cursors = None
        self.results = []
        self.lock = threading.Lock()
        self.wake = threading.Event()
        self.stop_ev = threading.Event()

    def stop(self):
        self.stop_ev.set()
        self.wake.set()

    # ---- جمع الصفوف الجديدة
    def _collect(self):
        tables, more = {}, False
        for name, cols in TABLES.items():
            start = max(0, int(self.cursors.get(name, 0)) - OVERLAP.get(name, 0))
            rows = self.db.q("SELECT %s FROM %s WHERE id>? ORDER BY id LIMIT ?" % (",".join(cols), name),
                             (start, self.batch))
            if not rows:
                continue
            if name == "raw_messages" and not self.send_bodies:
                for r in rows:
                    r["body"] = "[محجوب]"
            tables[name] = rows
            if len(rows) >= self.batch:
                more = True
        return tables, more

    # ---- دورة واحدة
    def push_once(self):
        tables, more = ({}, False) if self.cursors is None else self._collect()
        with self.lock:
            results, self.results = self.results, []
        body = {"inst": self.inst, "tables": tables, "overview": self.eng.overview(), "results": results}
        try:
            r = self.http.post(self.url + "/agent/push", timeout=30,
                               data=json.dumps(body, ensure_ascii=False, default=str).encode("utf-8"),
                               headers={"Content-Type": "application/json"})
            if r.status_code == 401:
                raise PermissionError("الموقع رفض التوكن")
            r.raise_for_status()
            d = r.json()
        except Exception:
            with self.lock:
                self.results = results + self.results
            raise
        self.cursors = d["cursors"]
        for c in d.get("commands") or []:
            threading.Thread(target=self._run_cmd, args=(c,), daemon=True, name="remote-cmd").start()
        return more

    def _run_cmd(self, c):
        try:
            if c.get("kind") not in self.allowed:
                raise ValueError("أمر غير مسموح")
            if not self.cfg.sim(c.get("sim")):
                raise ValueError("شريحة غير معروفة")
            self.eng.check_now(c["sim"])
            res = {"id": c["id"], "ok": True}
        except Exception as e:  # noqa
            res = {"id": c.get("id"), "ok": False, "error": "%s: %s" % (type(e).__name__, e)}
            log.warning("remote command failed: %s", res["error"])
        with self.lock:
            self.results.append(res)
        self.wake.set()

    def run(self):
        fails, state = 0, None
        while not self.stop_ev.is_set():
            more = False
            try:
                more = self.push_once()
                fails = 0
                if state is not True:
                    log.info("متصل بالموقع: %s", self.url)
                    state = True
            except Exception as e:  # noqa
                fails += 1
                if state is not False:
                    log.warning("فشلت المزامنة (سأعيد المحاولة): %s", e)
                    state = False
            if more and fails == 0:
                continue
            wait = self.interval if not fails else min(60, self.interval * 2 ** min(fails, 3))
            self.wake.wait(wait)
            self.wake.clear()
