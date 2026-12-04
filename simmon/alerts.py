import logging
import threading
import time

log = logging.getLogger("simmon.alerts")


class Alerts:
    """تنبيهات تيليجرام (اختيارية) مع منع التكرار عبر cooldown."""

    def __init__(self, cfg, db):
        self.cfg, self.db = cfg, db
        self._last = {}
        self._lock = threading.Lock()

    def send(self, text, key=None, cooldown=0, sim_id=None, level="alert", kind="alert"):
        if key and cooldown:
            with self._lock:
                if time.time() - self._last.get(key, 0) < cooldown:
                    return False
                self._last[key] = time.time()
        log.warning("ALERT: %s", text)
        try:
            self.db.add_event(sim_id, level, kind, text)
        except Exception:
            pass
        tg = self.cfg.settings.get("telegram") or {}
        token, chats = tg.get("token"), tg.get("chat_ids") or []
        if not token or not chats:
            return True
        # في خيط منفصل: انقطاع الإنترنت (مهلة 15ث لكل محادثة) لا يجمّد قراءة الرسائل/فحص الرصيد
        threading.Thread(target=self._telegram, args=(str(token), list(chats), text),
                         daemon=True, name="telegram").start()
        return True

    @staticmethod
    def _telegram(token, chats, text):
        try:
            import requests
        except ImportError:
            return
        for c in chats:
            try:
                r = requests.post("https://api.telegram.org/bot%s/sendMessage" % token,
                                  json={"chat_id": c, "text": text}, timeout=15)
                if not r.ok:
                    log.error("telegram HTTP %s", r.status_code)
            except Exception as e:
                # رسالة الخطأ تحوي الرابط كاملاً بما فيه التوكن: نحجبه قبل الكتابة بالسجل
                log.error("telegram failed: %s", str(e).replace(token, "***"))
