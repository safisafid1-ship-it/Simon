import csv
import io
from .util import now_str


def daily_summary(cfg, db, date):
    lines = ["📊 تقرير يوم %s" % date]
    for sim in cfg.sims:
        d = db.day_summary(sim.id, date)
        txs = db.transactions(sim.id, date=date, limit=10000)
        lines.append("")
        lines.append("📱 %s (%s)" % (sim.label, sim.number))
        if d["start"] is None:
            lines.append("لا توجد فحوصات بعد")
            continue
        lines.append("رصيد البداية: %.0f DA" % d["start"])
        lines.append("الداخل: +%.0f | الخارج: -%.0f" % (d["inflow"], d["outflow"]))
        lines.append("فرق غير مصرّح: %.0f DA" % d["undeclared"])
        lines.append("رصيد النهاية: %.0f DA" % d["end"])
        lines.append("عدد العمليات: %d | عدد الفحوصات: %d" % (len(txs), d["checks"]))
    return "\n".join(lines)


def _cell(v):
    """نص يبدأ بـ = + - @ يُفسَّر صيغة في Excel/CSV: نُبطله بعلامة اقتباس (الأرقام لا تُمسّ)."""
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + v
    return v


def tx_rows(db, sim_id=None, date_from=None, date_to=None):
    rows = db.transactions(sim_id, limit=100000, date_from=date_from, date_to=date_to)
    return [[_cell(x) for x in (r["ts"], r["sim_id"], r["type"], r["direction"], r["amount"],
                                r["counterparty"] or "", r["op_id"] or "")] for r in rows]


TX_HEAD = ["الوقت", "الشريحة", "النوع", "الاتجاه", "المبلغ", "الطرف الآخر", "رقم العملية"]
SNAP_HEAD = ["الوقت", "الشريحة", "رصيد البداية", "الداخل", "الخارج", "فرق غير مصرّح", "رصيد النهاية"]


def snap_rows(db, sim_id=None, date_from=None, date_to=None):
    rows = db.snapshots(sim_id, limit=100000)
    out = []
    for r in rows:
        d = r["ts"][:10]
        if date_from and d < date_from or date_to and d > date_to:
            continue
        out.append([_cell(r["ts"]), _cell(r["sim_id"]), r["balance_start"], r["inflow"], r["outflow"],
                    r["undeclared"], r["balance"]])
    return out


def export_csv(db, sim_id=None, date_from=None, date_to=None):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(TX_HEAD)
    w.writerows(tx_rows(db, sim_id, date_from, date_to))
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def export_xlsx(db, sim_id=None, date_from=None, date_to=None):
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Transactions"
    ws.append(TX_HEAD)
    for r in tx_rows(db, sim_id, date_from, date_to):
        ws.append(r)
    ws2 = wb.create_sheet("Snapshots")
    ws2.append(SNAP_HEAD)
    for r in snap_rows(db, sim_id, date_from, date_to):
        ws2.append(r)
    for sh in (ws, ws2):
        for col in sh.columns:
            sh.column_dimensions[col[0].column_letter].width = 18
    bio = io.BytesIO()
    wb.save(bio)
    return bio.getvalue()
