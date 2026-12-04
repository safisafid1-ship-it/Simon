"""مودم Huawei في وضع HiLink (لوحة ويب على 192.168.8.1) عبر مكتبة huawei-lte-api.
تنبيه: لم تُجرَّب على عتاد حقيقي بعد، اختبرها أول ما يتوفر الحاسوب."""
import time
from ..util import now_str
from .base import Modem, ModemError, SMS


class HiLinkModem(Modem):
    def __init__(self, cfg):
        self.id = cfg["id"]
        self.url = cfg.get("url", "http://192.168.8.1/")
        self.user = cfg.get("username")
        self.password = cfg.get("password")
        self.conn = None
        self.client = None

    def connect(self):
        try:
            from huawei_lte_api.Connection import Connection
            from huawei_lte_api.Client import Client
        except ImportError as e:
            raise ModemError("pip install huawei-lte-api") from e
        self.close()
        try:
            if self.user:
                self.conn = Connection(self.url, username=self.user, password=self.password)
            else:
                self.conn = Connection(self.url)
            self.client = Client(self.conn)
        except Exception as e:
            self.client = None
            raise ModemError("connect failed: %s" % e) from e

    def _c(self):
        if self.client is None:
            self.connect()
        return self.client

    def _wrap(self, fn):
        try:
            return fn(self._c())
        except ModemError:
            raise
        except Exception as e:
            self.close()  # نعيد الاتصال في المحاولة التالية
            raise ModemError(str(e)) from e

    def status(self):
        def f(c):
            st = c.monitoring.status()
            return {"signal": st.get("SignalIcon"), "network": st.get("CurrentNetworkType"),
                    "sim": st.get("SimStatus"), "conn": st.get("ConnectionStatus")}
        return self._wrap(f)

    def read_sms(self):
        from huawei_lte_api.enums.sms import BoxTypeEnum

        def f(c):
            r = c.sms.get_sms_list(page=1, box_type=BoxTypeEnum.LOCAL_INBOX, read_count=50,
                                   sort_type=0, ascending=0, unread_preferred=0)
            msgs = (r.get("Messages") or {}).get("Message") if isinstance(r, dict) else None
            if not msgs:
                return []
            if isinstance(msgs, dict):
                msgs = [msgs]
            out = []
            for m in msgs:
                out.append(SMS(str(m.get("Index")), m.get("Phone") or "", m.get("Content") or "",
                               (m.get("Date") or now_str())[:19]))
            return out
        return self._wrap(f)

    def delete_sms(self, ref):
        self._wrap(lambda c: c.sms.delete_sms([int(ref)]))

    def send_sms(self, number, text):
        self._wrap(lambda c: c.sms.send_sms([number], text))

    def send_ussd(self, code, timeout=30):
        def f(c):
            try:
                c.ussd.release()
            except Exception:
                pass
            c.ussd.send(code)
            deadline = time.time() + timeout
            while time.time() < deadline:
                time.sleep(1.5)
                try:
                    r = c.ussd.get()
                except Exception:
                    continue  # الرد لم يصل بعد
                content = r.get("content") if isinstance(r, dict) else None
                if content:
                    try:
                        c.ussd.release()
                    except Exception:
                        pass
                    return content
            raise ModemError("USSD timeout")
        return self._wrap(f)

    def close(self):
        try:
            if self.conn:
                self.conn.close()
        except Exception:
            pass
        self.conn = self.client = None
