import json
import sqlite3
import threading
from .util import now_str, sha1

SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS raw_messages(
  id INTEGER PRIMARY KEY, sim_id TEXT, ts TEXT, sender TEXT, body TEXT,
  hash TEXT UNIQUE, parsed INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS transactions(
  id INTEGER PRIMARY KEY, sim_id TEXT, ts TEXT, type TEXT, direction TEXT,
  amount REAL, counterparty TEXT, op_id TEXT, raw_id INTEGER, dedupe TEXT,
  snapshot_id INTEGER, UNIQUE(sim_id, dedupe));
CREATE TABLE IF NOT EXISTS snapshots(
  id INTEGER PRIMARY KEY, sim_id TEXT, ts TEXT, balance REAL, components TEXT,
  raw TEXT, expiry TEXT, balance_start REAL, inflow REAL, outflow REAL,
  undeclared REAL, baseline INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS ussd_log(
  id INTEGER PRIMARY KEY, sim_id TEXT, ts TEXT, code TEXT, response TEXT,
  ok INTEGER, source TEXT);
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY, ts TEXT, sim_id TEXT, level TEXT, kind TEXT, message TEXT);
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
CREATE INDEX IF NOT EXISTS i_tx ON transactions(sim_id, ts);
CREATE INDEX IF NOT EXISTS i_snap ON snapshots(sim_id, ts);
"""


class DB:
    def __init__(self, path):
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        with self.lock:
            self.conn.executescript(SCHEMA)
            cols = [r["name"] for r in self.conn.execute("PRAGMA table_info(raw_messages)")]
            if "status" not in cols:
                self.conn.execute("ALTER TABLE raw_messages ADD COLUMN status TEXT DEFAULT 'unmatched'")
                self.conn.commit()

    def q(self, sql, args=()):
        with self.lock:
            return [dict(r) for r in self.conn.execute(sql, args).fetchall()]

    def x(self, sql, args=()):
        with self.lock:
            cur = self.conn.execute(sql, args)
            self.conn.commit()
            return cur

    # ---- messages / transactions
    def add_raw(self, sim_id, ts, sender, body):
        h = sha1("%s|%s|%s|%s" % (sim_id, ts, sender, body))
        try:
            cur = self.x("INSERT INTO raw_messages(sim_id,ts,sender,body,hash) VALUES(?,?,?,?,?)",
                         (sim_id, ts, sender, body, h))
            return cur.lastrowid, h
        except sqlite3.IntegrityError:
            return None, h

    def raw_by_hash(self, h):
        r = self.q("SELECT id, status FROM raw_messages WHERE hash=?", (h,))
        return r[0] if r else None

    def set_raw_status(self, raw_id, status):
        """status: نوع العملية (مثل recharge_in) | unmatched | ignored (مرسل غير مسموح)"""
        self.x("UPDATE raw_messages SET status=?, parsed=? WHERE id=?",
               (status, 1 if status not in ("unmatched", "ignored", "error") else 0, raw_id))

    def vault(self, sim_id=None, status=None, text=None, limit=200):
        sql, a = "SELECT * FROM raw_messages WHERE 1=1", []
        if sim_id:
            sql += " AND sim_id=?"; a.append(sim_id)
        if status:
            sql += " AND status=?"; a.append(status)
        if text:
            sql += " AND (body LIKE ? OR sender LIKE ?)"; a += ["%" + text + "%"] * 2
        return self.q(sql + " ORDER BY id DESC LIMIT ?", a + [limit])

    def add_tx(self, sim_id, ts, p, raw_id, dedupe):
        try:
            cur = self.x(
                "INSERT INTO transactions(sim_id,ts,type,direction,amount,counterparty,op_id,raw_id,dedupe)"
                " VALUES(?,?,?,?,?,?,?,?,?)",
                (sim_id, ts, p["type"], p["direction"], p["amount"], p.get("counterparty"),
                 p.get("op_id"), raw_id, dedupe))
            return cur.lastrowid
        except sqlite3.IntegrityError:
            return None

    def unreconciled(self, sim_id):
        return self.q("SELECT * FROM transactions WHERE sim_id=? AND snapshot_id IS NULL", (sim_id,))

    def mark_reconciled(self, ids, snap_id):
        with self.lock:
            for i in ids:
                self.conn.execute("UPDATE transactions SET snapshot_id=? WHERE id=?", (snap_id, i))
            self.conn.commit()

    # ---- snapshots
    def add_snapshot(self, s):
        cur = self.x(
            "INSERT INTO snapshots(sim_id,ts,balance,components,raw,expiry,balance_start,inflow,outflow,undeclared,baseline)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (s["sim_id"], s["ts"], s["balance"], json.dumps(s.get("components") or {}), s.get("raw"),
             s.get("expiry"), s["balance_start"], s["inflow"], s["outflow"], s["undeclared"],
             1 if s.get("baseline") else 0))
        return cur.lastrowid

    def last_snapshot(self, sim_id):
        r = self.q("SELECT * FROM snapshots WHERE sim_id=? ORDER BY id DESC LIMIT 1", (sim_id,))
        return r[0] if r else None

    def snapshots(self, sim_id=None, date=None, limit=200):
        sql, a = "SELECT * FROM snapshots WHERE 1=1", []
        if sim_id:
            sql += " AND sim_id=?"; a.append(sim_id)
        if date:
            sql += " AND ts LIKE ?"; a.append(date + "%")
        return self.q(sql + " ORDER BY id DESC LIMIT ?", a + [limit])

    def series(self, sim_id, since):
        return self.q("SELECT ts,balance,undeclared FROM snapshots WHERE sim_id=? AND ts>=? ORDER BY id",
                      (sim_id, since))

    def transactions(self, sim_id=None, date=None, limit=500, date_from=None, date_to=None):
        sql, a = "SELECT * FROM transactions WHERE 1=1", []
        if sim_id:
            sql += " AND sim_id=?"; a.append(sim_id)
        if date:
            sql += " AND ts LIKE ?"; a.append(date + "%")
        if date_from:
            sql += " AND ts>=?"; a.append(date_from)
        if date_to:
            sql += " AND ts<=?"; a.append(date_to + " 23:59:59")
        return self.q(sql + " ORDER BY ts DESC, id DESC LIMIT ?", a + [limit])

    def unparsed(self, sim_id=None, limit=100):
        sql, a = "SELECT * FROM raw_messages WHERE status='unmatched'", []
        if sim_id:
            sql += " AND sim_id=?"; a.append(sim_id)
        return self.q(sql + " ORDER BY id DESC LIMIT ?", a + [limit])

    def day_summary(self, sim_id, date):
        """نظرة الحركة اليومية: رصيد البداية، الداخل، الخارج، الفرق، رصيد النهاية."""
        snaps = self.q("SELECT * FROM snapshots WHERE sim_id=? AND ts LIKE ? ORDER BY id",
                       (sim_id, date + "%"))
        if snaps:
            return {"start": snaps[0]["balance_start"], "end": snaps[-1]["balance"],
                    "inflow": round(sum(s["inflow"] for s in snaps), 2),
                    "outflow": round(sum(s["outflow"] for s in snaps), 2),
                    "undeclared": round(sum(s["undeclared"] for s in snaps), 2),
                    "checks": len(snaps), "last_check": snaps[-1]["ts"]}
        prev = self.q("SELECT * FROM snapshots WHERE sim_id=? AND ts<? ORDER BY id DESC LIMIT 1",
                      (sim_id, date))
        b = prev[0]["balance"] if prev else None
        return {"start": b, "end": b, "inflow": 0, "outflow": 0, "undeclared": 0, "checks": 0,
                "last_check": prev[0]["ts"] if prev else None}

    # ---- logs
    def log_ussd(self, sim_id, code, response, ok, source):
        self.x("INSERT INTO ussd_log(sim_id,ts,code,response,ok,source) VALUES(?,?,?,?,?,?)",
               (sim_id, now_str(), code, response, 1 if ok else 0, source))

    def ussd_log(self, sim_id=None, limit=50):
        sql, a = "SELECT * FROM ussd_log WHERE 1=1", []
        if sim_id:
            sql += " AND sim_id=?"; a.append(sim_id)
        return self.q(sql + " ORDER BY id DESC LIMIT ?", a + [limit])

    def add_event(self, sim_id, level, kind, message):
        self.x("INSERT INTO events(ts,sim_id,level,kind,message) VALUES(?,?,?,?,?)",
               (now_str(), sim_id, level, kind, message))

    def events(self, limit=100):
        return self.q("SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,))

    def get_meta(self, k, default=None):
        r = self.q("SELECT v FROM meta WHERE k=?", (k,))
        return r[0]["v"] if r else default

    def set_meta(self, k, v):
        self.x("INSERT INTO meta(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, v))
