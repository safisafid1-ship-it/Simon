import re
import sqlite3
import threading

from simmon.db import DB
from simmon.syncspec import TABLES

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:  # SQLite فقط
    psycopg = None

INT_COLS = {"id", "raw_id", "parsed", "snapshot_id", "baseline"}
REAL_COLS = {"amount", "balance", "balance_start", "inflow", "outflow", "undeclared"}


def _ddl():
    out = []
    for t, cols in TABLES.items():
        defs = ["inst TEXT NOT NULL"]
        for c in cols:
            ty = "INTEGER" if c in INT_COLS else "DOUBLE PRECISION" if c in REAL_COLS else "TEXT"
            defs.append("%s %s" % (c, ty))
        defs.append("PRIMARY KEY(inst,id)")
        out.append("CREATE TABLE IF NOT EXISTS %s(%s)" % (t, ",".join(defs)))
        if "sim_id" in cols and "ts" in cols:
            out.append("CREATE INDEX IF NOT EXISTS i_%s ON %s(sim_id, ts)" % (t, t))
    out.append("CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT)")
    return out


_DATA = re.compile(r"FROM (raw_messages|transactions|snapshots|events)\b")


class HubDB(DB):
    """نفس واجهة DB المحلية (فتعمل التقارير والتصدير كما هي) لكن فوق SQLite أو PostgreSQL."""

    def __init__(self, url=None, path="data/hub.db"):
        self.lock = threading.RLock()
        self.scope = None   # inst الحاسوب الحالي: كل قراءات اللوحة تقتصر عليه (إعادة تثبيت = inst جديد لا يختلط بالقديم)
        self.pg = bool(url)
        self.url = url
        if self.pg:
            if psycopg is None:
                raise RuntimeError("ثبّت psycopg[binary] لاستخدام PostgreSQL")
            self._connect()
        else:
            self.conn = sqlite3.connect(path, check_same_thread=False)
            self.conn.row_factory = sqlite3.Row
            self.conn.execute("PRAGMA journal_mode=WAL")
        for s in _ddl():
            self.x(s)

    def _connect(self):
        self.conn = psycopg.connect(self.url, autocommit=True, row_factory=dict_row)

    def _pg(self, fn):
        with self.lock:
            for attempt in (0, 1):
                try:
                    return fn()
                except (psycopg.OperationalError, psycopg.InterfaceError):
                    if attempt:
                        raise
                    try:
                        self.conn.close()
                    except Exception:
                        pass
                    self._connect()  # Neon يقطع الاتصال الخامل

    def _scoped(self, sql, args):
        if not self.scope or "inst=" in sql or not _DATA.search(sql):
            return sql, tuple(args)
        if " WHERE " in sql:
            sql = sql.replace(" WHERE ", " WHERE inst=? AND ", 1)
        elif " ORDER BY" in sql:
            sql = sql.replace(" ORDER BY", " WHERE inst=? ORDER BY", 1)
        else:
            sql += " WHERE inst=?"
        return sql, (self.scope,) + tuple(args)

    def q(self, sql, args=()):
        sql, args = self._scoped(sql, args)
        if not self.pg:
            return super().q(sql, args)

        def fn():
            with self.conn.cursor() as cur:
                cur.execute(sql.replace("?", "%s"), args)
                return [dict(r) for r in cur.fetchall()]
        return self._pg(fn)

    def x(self, sql, args=()):
        if not self.pg:
            return super().x(sql, args)

        def fn():
            with self.conn.cursor() as cur:
                cur.execute(sql.replace("?", "%s"), args)
                return cur
        return self._pg(fn)

    # ---- المزامنة
    def upsert_many(self, inst, table, rows):
        cols = TABLES[table]
        names = ",".join(["inst"] + cols)
        marks = ",".join(["?"] * (len(cols) + 1))
        upd = ",".join("%s=excluded.%s" % (c, c) for c in cols if c != "id")
        sql = ("INSERT INTO %s(%s) VALUES(%s) ON CONFLICT(inst,id) DO UPDATE SET %s"
               % (table, names, marks, upd))
        data = [(inst,) + tuple(r.get(c) for c in cols) for r in rows]
        if not data:
            return
        if self.pg:
            def fn():
                with self.conn.transaction():
                    with self.conn.cursor() as cur:
                        cur.executemany(sql.replace("?", "%s"), data)
            self._pg(fn)
        else:
            with self.lock:
                self.conn.executemany(sql, data)
                self.conn.commit()

    def cursors(self, inst):
        out = {}
        for t in TABLES:
            r = self.q("SELECT MAX(id) AS m FROM %s WHERE inst=?" % t, (inst,))
            out[t] = int(r[0]["m"] or 0) if r else 0
        return out
