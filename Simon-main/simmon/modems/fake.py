"""مودم وهمي للاختبار بدون عتاد: يحاكي الرصيد والرسائل وأكواد USSD."""
import random
import re
import threading
import time
from ..util import now_str
from .base import Modem, ModemError, SMS


class FakeModem(Modem):
    def __init__(self, cfg):
        self.id = cfg["id"]
        self.main = float(cfg.get("main", 380))
        self.gaming = float(cfg.get("gaming", 21110))
        self.inbox = []
        self.n = 0
        self.lock = threading.RLock()
        self.auto = bool(cfg.get("auto_events", False))
        self.auto_every = float(cfg.get("auto_every_sec", 20))
        self._last_auto = time.time()
        self.offline = False
        self.msisdn = str(cfg.get("msisdn", "0770000001"))
        self.balance_tpl = cfg.get(
            "balance_template",
            "Crédit {main} DA. Bonus Gaming{gaming} DA valables au 24/12/26 + Bonus Data")

    # ---- أدوات للاختبار
    def _add_sms(self, sender, body):
        self.n += 1
        self.inbox.append(SMS(str(self.n), sender, body, now_str()))

    def inject_sms(self, sender, body):
        with self.lock:
            self._add_sms(sender, body)

    def inject_recharge(self, amount, counterparty="0770123456", sender="700"):
        with self.lock:
            self.main += amount
            self._add_sms(sender, "Vous avez recu %d DA de %s. Operation %d." % (
                amount, counterparty, random.randint(10**7, 10**8)))

    def inject_deduction(self, amount):
        """خصم بدون رسالة (استهلاك/اقتطاع غير مصرّح)."""
        with self.lock:
            self.main -= amount

    def _tick(self):
        if not self.auto or time.time() - self._last_auto < self.auto_every:
            return
        self._last_auto = time.time()
        r = random.random()
        if r < 0.5:
            self.inject_recharge(random.choice([100, 200, 500, 1000]),
                                 "07%08d" % random.randint(0, 10**8 - 1))
        elif r < 0.8:
            self.inject_deduction(random.choice([5, 10, 25]))

    # ---- واجهة المودم
    def status(self):
        if self.offline:
            raise ModemError("fake modem offline")
        return {"signal": 4, "network": "FAKE", "info": "simulated"}

    def read_sms(self):
        if self.offline:
            raise ModemError("fake modem offline")
        with self.lock:
            self._tick()
            return list(self.inbox)

    def delete_sms(self, ref):
        with self.lock:
            self.inbox = [m for m in self.inbox if m.ref != str(ref)]

    def send_ussd(self, code, timeout=30):
        if self.offline:
            raise ModemError("fake modem offline")
        with self.lock:
            self._tick()
            if code in ("*99#", "*101#", "*113*1*1*1#"):   # كشف رقم الشريحة (جيزي/موبيليس/أوريدو)
                return "Votre numero est le %s" % self.msisdn
            m = re.match(r"^\*\d+\*(\d+)\*(\d+)#$", code)
            if m:  # تحويل رصيد: *710*NUMBER*AMOUNT#
                number, amount = m.group(1), float(m.group(2))
                if self.main < amount:
                    return "Solde insuffisant."
                self.main -= amount
                self._add_sms("700", "Transfert de %d DA vers %s reussi. Ref %d" % (
                    amount, number, random.randint(10**7, 10**8)))
                return "Votre demande est en cours de traitement."
            if re.match(r"^\*\d+#$", code):
                return self.balance_tpl.format(main="%.0f" % self.main, gaming="%.0f" % self.gaming)
            return "Code invalide."

    def send_sms(self, number, text):
        pass
