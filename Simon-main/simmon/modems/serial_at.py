"""مودم في وضع Stick (منفذ COM) عبر أوامر AT. لم يُجرَّب على عتاد حقيقي بعد."""
import re
import time
from ..gsm import decode_ussd, maybe_ucs2
from .base import Modem, ModemError, SMS


class SerialATModem(Modem):
    def __init__(self, cfg):
        self.id = cfg["id"]
        self.port = cfg["port"]            # COM3 أو /dev/ttyUSB0
        self.baud = int(cfg.get("baud", 115200))
        self.ser = None
        self._charset = None

    def connect(self):
        try:
            import serial
        except ImportError as e:
            raise ModemError("pip install pyserial") from e
        self.close()
        try:
            self.ser = serial.Serial(self.port, self.baud, timeout=0.3)
            self._cmd("AT")
            self._cmd("ATE0")
            self._cmd("AT+CMGF=1")
            self._charset = None
        except Exception as e:
            self.ser = None
            raise ModemError("connect failed: %s" % e) from e

    def _cmd(self, cmd, timeout=5, wait=("OK", "ERROR", "+CME ERROR", "+CMS ERROR")):
        if self.ser is None:
            self.connect()
        self.ser.reset_input_buffer()
        self.ser.write((cmd + "\r").encode())
        buf, end = "", time.time() + timeout
        while time.time() < end:
            chunk = self.ser.read(256)
            if chunk:
                buf += chunk.decode("latin-1")
                if any(re.search(r"(^|\r\n)" + re.escape(w), buf) for w in wait):
                    break
        if "ERROR" in buf and "+CUSD" not in buf:
            raise ModemError("%s -> %s" % (cmd, buf.strip()))
        return buf

    def _set_charset(self, cs):
        if self._charset != cs:
            self._cmd('AT+CSCS="%s"' % cs)
            self._charset = cs

    def status(self):
        try:
            r = self._cmd("AT+CSQ")
            m = re.search(r"\+CSQ:\s*(\d+)", r)
            return {"signal": int(m.group(1)) if m else None}
        except ModemError:
            self.close()
            raise

    def read_sms(self):
        self._set_charset("UCS2")
        raw = self._cmd('AT+CMGL="ALL"', timeout=10)
        out, cur = [], None
        for line in raw.replace("\r", "").split("\n"):
            m = re.match(r'\+CMGL:\s*(\d+),"[^"]*","([^"]*)",[^,]*,"([^"]*)"', line)
            if m:
                if cur:
                    out.append(cur)
                ts = m.group(3)
                t = re.match(r"(\d\d)/(\d\d)/(\d\d),(\d\d:\d\d:\d\d)", ts)
                ts = "20%s-%s-%s %s" % (t.group(1), t.group(2), t.group(3), t.group(4)) if t else ts
                cur = [m.group(1), maybe_ucs2(m.group(2)), [], ts]
            elif cur is not None and line.strip() not in ("OK", ""):
                cur[2].append(line)
        if cur:
            out.append(cur)
        return [SMS(i, s, maybe_ucs2("\n".join(b).strip()), ts) for i, s, b, ts in out]

    def delete_sms(self, ref):
        self._cmd("AT+CMGD=%s" % ref)

    def send_sms(self, number, text):
        self._set_charset("IRA")
        self._cmd('AT+CMGS="%s"' % number, wait=(">",))
        self.ser.write(text.encode() + b"\x1a")
        time.sleep(3)

    def send_ussd(self, code, timeout=30):
        self._set_charset("IRA")
        buf = self._cmd('AT+CUSD=1,"%s",15' % code, timeout=timeout, wait=("+CUSD:", "ERROR"))
        end = time.time() + timeout
        while time.time() < end:
            buf += self.ser.read(512).decode("latin-1")
            m = re.search(r'\+CUSD:\s*(\d)(?:,"(.*?)"(?:,(\d+))?)?\s*\r?\n', buf, re.S)
            if m or "+CUSD:" in buf and buf.rstrip().endswith('"'):
                break
        m = re.search(r'\+CUSD:\s*(\d)(?:,"(.*)"(?:,(\d+))?)?', buf, re.S)
        if not m:
            raise ModemError("USSD timeout")
        if m.group(1) == "1":
            try:
                self._cmd("AT+CUSD=2", timeout=3)
            except ModemError:
                pass
        return decode_ussd(m.group(2) or "", int(m.group(3) or 15))

    def close(self):
        try:
            if self.ser:
                self.ser.close()
        except Exception:
            pass
        self.ser = None
