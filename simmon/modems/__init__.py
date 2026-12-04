from .base import Modem, ModemError, SMS


def make_modem(cfg):
    t = cfg.get("type", "fake")
    if t == "fake":
        from .fake import FakeModem
        return FakeModem(cfg)
    if t == "hilink":
        from .hilink import HiLinkModem
        return HiLinkModem(cfg)
    if t in ("serial", "at"):
        from .serial_at import SerialATModem
        return SerialATModem(cfg)
    raise ValueError("unknown modem type: %s" % t)
