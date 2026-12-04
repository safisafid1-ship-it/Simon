import copy
import glob
import os
import yaml

DEFAULTS = {
    "check_interval_min": 30,     # فحص الرصيد كل كم دقيقة
    "sms_poll_sec": 15,           # قراءة الرسائل كل كم ثانية
    "tolerance": 1.0,             # فرق مسموح (DA) قبل اعتباره غير مصرّح
    "undeclared_alert": "both",   # both | positive | negative | off
    "undeclared_alert_min": 1.0,  # أقل فرق يُرسل عنه تنبيه
    "low_balance_alert": 0,       # 0 = معطّل
    "expiry_warn_days": 3,
    "delete_after_save": True,    # حذف الرسالة من المودم بعد حفظها
    "notify_on": ["recharge_in"], # أنواع العمليات التي ترسل تنبيهاً فورياً
    "ussd_retries": 1,
}


def deep_set(d, dotted, value):
    keys = dotted.split(".")
    for k in keys[:-1]:
        d = d.setdefault(k, {})
    d[keys[-1]] = value


def deep_merge(base, extra):
    out = copy.deepcopy(base)
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def read_yaml(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def compile_recharge(prof):
    """يحوّل متغيرات recharge (keywords/amount/counterparty/op_id) إلى قاعدة تعبئة واحدة في sms_rules."""
    rc = prof.get("recharge")
    if not isinstance(rc, dict):
        return
    kws = rc.get("keywords") or []
    if isinstance(kws, str):
        kws = [kws]
    vars_ = {k: str(rc[k]) for k in ("amount", "counterparty", "op_id") if rc.get(k)}
    prof["sms_rules"] = [{
        "type": "recharge_in", "direction": "in",
        "match": "|".join("(?:%s)" % k for k in kws) if kws else ".",
        "vars": vars_,
    }]


class Sim:
    def __init__(self, d, profile, defaults):
        self.id = d["id"]
        self.number = str(d.get("number", ""))
        self.modem = d.get("modem")
        self.profile_name = d.get("profile")
        self.profile = profile
        self.label = d.get("label", self.id)
        self._defaults = defaults

    def opt(self, name, default=None):
        if name in self.profile:
            return self.profile[name]
        if name in self._defaults:
            return self._defaults[name]
        return default

    def get(self, dotted, default=None):
        cur = self.profile
        for k in dotted.split("."):
            if not isinstance(cur, dict) or k not in cur:
                return default
            cur = cur[k]
        return cur


class Config:
    def __init__(self, directory="config"):
        self.dir = directory
        self.fast = False
        self.load()

    def load(self):
        st = read_yaml(os.path.join(self.dir, "settings.yaml"))
        modems = st.get("modems", [])
        defaults = {**DEFAULTS, **(st.get("defaults") or {})}

        raw = {}
        for p in sorted(glob.glob(os.path.join(self.dir, "profiles", "*.yaml"))):
            d = read_yaml(p)
            raw[d.get("name") or os.path.splitext(os.path.basename(p))[0]] = d

        def resolve(name, seen=()):
            if name in seen:
                raise ValueError("circular extends: %s" % name)
            if name not in raw:
                raise ValueError("unknown profile in extends: %s" % name)
            d = raw[name]
            if d.get("extends"):
                d = deep_merge(resolve(d["extends"], seen + (name,)), d)
            return d

        profiles = {n: resolve(n) for n in raw}
        for p in profiles.values():
            compile_recharge(p)

        sims = []
        sd = read_yaml(os.path.join(self.dir, "sims.yaml")).get("sims", [])
        used_modems = set()
        for d in sd:
            if d.get("enabled", True) is False:
                continue
            if d["profile"] not in profiles:
                raise ValueError("SIM %s: unknown profile %s" % (d["id"], d["profile"]))
            if d.get("modem") in used_modems:
                raise ValueError("modem %s used by more than one SIM" % d.get("modem"))
            used_modems.add(d.get("modem"))
            prof = copy.deepcopy(profiles[d["profile"]])
            skip = {"id", "number", "modem", "profile", "overrides", "label", "enabled"}
            for k, v in d.items():
                if k not in skip:
                    prof[k] = v
            for dotted, v in (d.get("overrides") or {}).items():
                deep_set(prof, dotted, v)
            compile_recharge(prof)
            sims.append(Sim(d, prof, defaults))
        # كل شيء سليم: نبدّل دفعة واحدة
        self.settings, self.modems, self.defaults = st, modems, defaults
        self.profiles, self.sims = profiles, sims

    def sim(self, sim_id):
        for s in self.sims:
            if s.id == sim_id:
                return s
        return None
