import re
import hashlib
from datetime import datetime


def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def sha1(s):
    return hashlib.sha1(s.encode("utf-8", "ignore")).hexdigest()


def parse_amount(s):
    """يحوّل نصاً مثل '1.250,50' أو '380' أو '1 250' إلى رقم."""
    s = str(s).replace("\u00a0", " ").replace(" ", "")
    s = re.sub(r"[^\d.,\-]", "", s)
    if not re.search(r"\d", s):
        raise ValueError("no number in %r" % s)
    if "," in s and "." in s:
        decimal = "," if s.rfind(",") > s.rfind(".") else "."
    elif "," in s or "." in s:
        sep = "," if "," in s else "."
        parts = s.split(sep)
        decimal = sep if (len(parts) == 2 and len(parts[1]) in (1, 2)) else None
    else:
        decimal = None
    if decimal:
        intpart, _, frac = s.rpartition(decimal)
        s = re.sub(r"[.,]", "", intpart) + "." + frac
    else:
        s = re.sub(r"[.,]", "", s)
    return round(float(s), 2)


def parse_date_flex(s):
    for fmt in ("%d/%m/%y", "%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(s.strip(), fmt)
        except ValueError:
            pass
    return None
