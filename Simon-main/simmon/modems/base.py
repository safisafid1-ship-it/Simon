from dataclasses import dataclass


class ModemError(Exception):
    pass


@dataclass
class SMS:
    ref: str      # معرّف الرسالة داخل المودم (للحذف)
    sender: str
    body: str
    ts: str       # 'YYYY-MM-DD HH:MM:SS'


class Modem:
    id = "modem"

    def connect(self):
        pass

    def status(self):
        """يرجع dict مثل {'signal': 4, 'network': 'LTE'} أو يرفع ModemError."""
        raise NotImplementedError

    def read_sms(self):
        raise NotImplementedError

    def delete_sms(self, ref):
        raise NotImplementedError

    def send_ussd(self, code, timeout=30):
        raise NotImplementedError

    def send_sms(self, number, text):
        raise NotImplementedError

    def close(self):
        pass
