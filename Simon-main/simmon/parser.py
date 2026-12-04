import re
from .util import parse_amount, sha1

FLAGS = re.I | re.S


def parse_balance(profile, text):
    """يستخرج الرصيد الإجمالي ومكوّناته من رد USSD حسب بروفايل المشغّل."""
    bc = profile.get("balance_check") or {}
    pats = bc.get("parse") or {}
    comps = {}
    for name, pat in pats.items():
        m = re.search(pat, text or "", FLAGS)
        if m:
            comps[name] = parse_amount(m.group(1))
    keys = bc.get("total") or list(pats)[:1]
    if not keys or keys[0] not in comps:
        return None
    total = round(sum(comps.get(k, 0.0) for k in keys), 2)
    expiry = None
    if bc.get("expiry"):
        m = re.search(bc["expiry"], text or "", FLAGS)
        expiry = m.group(1) if m else None
    return {"total": total, "components": comps, "expiry": expiry}


def sender_allowed(profile, sender):
    """هل المرسل ضمن allowed_senders (مطابقة تامة بلا حساسية للحالة)؟ فارغة = الكل."""
    allowed = profile.get("allowed_senders") or []
    if not allowed:
        return True
    s = (sender or "").strip().lower()
    return s in [str(a).strip().lower() for a in allowed]


def parse_number(profile, text):
    """يستخرج رقم الشريحة (0XXXXXXXXX) من رد USSD؛ regex مخصص عبر number_check.parse."""
    nc = profile.get("number_check") or {}
    pat = nc.get("parse") or r"(?<!\d)(?:\+?213|0)?([567]\d{8})(?!\d)"
    m = re.search(pat, text or "", FLAGS)
    if not m:
        return None
    d = re.sub(r"\D", "", m.group(1) if m.re.groups else m.group(0))
    if d.startswith("213") and len(d) == 12:
        d = "0" + d[3:]
    elif len(d) == 9:
        d = "0" + d
    return d if len(d) == 10 and d.startswith("0") else None


def parse_sms(profile, sender, body):
    """يطابق الرسالة مع قواعد التعبئة فقط (direction: in). يرجع أول مطابقة أو None."""
    for rule in profile.get("sms_rules") or []:
        if rule.get("enabled", True) is False:
            continue
        if rule.get("direction", "info") != "in":   # رسائل التعبئة فقط
            continue
        if rule.get("sender") and not re.fullmatch(rule["sender"], (sender or "").strip(), re.I):
            continue
        m = re.search(rule["match"], body or "", FLAGS)
        if not m:
            continue
        g = dict(m.groupdict())
        for key, pat in (rule.get("vars") or {}).items():   # متغيرات التعبئة المعرّفة في البروفايل
            vm = re.search(pat, body or "", FLAGS)
            if vm:
                g[key] = vm.group(1) if vm.re.groups else vm.group(0)
        if rule.get("vars") and not g.get("amount"):
            continue
        for key, idx in (rule.get("fields") or {}).items():
            if g.get(key) is None:
                try:
                    g[key] = m.group(idx)
                except (IndexError, re.error):
                    pass
        amount = parse_amount(g["amount"]) if g.get("amount") else 0.0
        return {
            "type": rule["type"],
            "direction": rule.get("direction", "info"),
            "amount": amount,
            "counterparty": g.get("counterparty"),
            "op_id": g.get("op_id"),
        }
    return None


def dedupe_key(parsed, raw_hash):
    if parsed.get("op_id"):
        return "op:%s" % parsed["op_id"]
    return "h:" + sha1("%s|%s|%s|%s" % (parsed["type"], parsed["amount"],
                                          parsed.get("counterparty"), raw_hash))
