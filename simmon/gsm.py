"""فك ترميز ردود USSD (GSM 7-bit / UCS2 hex) التي تعيدها بعض المودمات."""
import re

GSM = ("@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞ\x1bÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?"
       "¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà")
EXT = {0x0A: "\f", 0x14: "^", 0x28: "{", 0x29: "}", 0x2F: "\\", 0x3C: "[",
       0x3D: "~", 0x3E: "]", 0x40: "|", 0x65: "€"}
HEX = re.compile(r"^[0-9A-Fa-f]+$")


def unpack7(hexstr):
    data = bytes.fromhex(hexstr)
    acc = bits = 0
    sept = []
    for b in data:
        acc |= b << bits
        bits += 8
        while bits >= 7:
            sept.append(acc & 0x7F)
            acc >>= 7
            bits -= 7
    out, esc = [], False
    for s in sept:
        if esc:
            out.append(EXT.get(s, " "))
            esc = False
        elif s == 0x1B:
            esc = True
        else:
            out.append(GSM[s])
    return "".join(out)


def pack7(text):  # للاختبارات فقط
    acc = bits = 0
    out = bytearray()
    for c in text:
        acc |= GSM.index(c) << bits
        bits += 7
        while bits >= 8:
            out.append(acc & 0xFF)
            acc >>= 8
            bits -= 8
    if bits:
        out.append(acc & 0xFF)
    return out.hex().upper()


def decode_ussd(text, dcs=15):
    t = (text or "").strip()
    if not t or not HEX.match(t) or len(t) % 2:
        return t
    try:
        if dcs in (8, 72):
            return bytes.fromhex(t).decode("utf-16-be")
        if len(t) >= 16:
            d = unpack7(t)
            if d.isprintable() or "\n" in d:
                return d
    except Exception:
        pass
    return t


def maybe_ucs2(s):
    s = (s or "").strip()
    if len(s) >= 8 and len(s) % 4 == 0 and HEX.match(s):
        try:
            d = bytes.fromhex(s).decode("utf-16-be")
            if d.isprintable() or "\n" in d:
                return d
        except Exception:
            pass
    return s
