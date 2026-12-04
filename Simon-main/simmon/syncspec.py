"""مواصفة المزامنة المشتركة بين الوكيل (حاسوبك) والموقع (hub). بدون أي اعتماديات."""

# الجداول والأعمدة التي تُرفع للموقع (كلها تملك id تصاعدي محلي)
TABLES = {
    "raw_messages": ["id", "sim_id", "ts", "sender", "body", "hash", "parsed", "status"],
    "transactions": ["id", "sim_id", "ts", "type", "direction", "amount", "counterparty",
                     "op_id", "raw_id", "dedupe", "snapshot_id"],
    "snapshots": ["id", "sim_id", "ts", "balance", "components", "raw", "expiry",
                  "balance_start", "inflow", "outflow", "undeclared", "baseline"],
    "events": ["id", "ts", "sim_id", "level", "kind", "message"],
}
# رسائل SMS تتغير حالتها بعد الإدخال، فنعيد إرسال آخر N صف في كل دورة
OVERLAP = {"raw_messages": 50}
