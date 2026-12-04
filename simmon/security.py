"""أدوات أمان مشتركة بين اللوحة المحلية والموقع (hub)."""
from urllib.parse import urlparse

LOOPBACK = ("127.0.0.1", "localhost", "::1", "[::1]")

# الصفحة تستعمل سكربت/ستايل مضمّناً وخطوط Google فقط؛ كل ما عدا ذلك محجوب (يمنع تسريب البيانات لو حدث XSS)
CSP = ("default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline' https://fonts.googleapis.com; "
       "font-src https://fonts.gstatic.com; img-src data:; connect-src 'self'; form-action 'self'; "
       "base-uri 'none'; frame-ancestors 'none'")

HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": CSP,
}


def host_only(h):
    """يستخرج اسم المضيف من ترويسة Host (بدون المنفذ)."""
    h = (h or "").strip().lower()
    if h.startswith("["):
        return h.split("]")[0] + "]"
    return h.split(":")[0]


def host_ok(host_header, allowed):
    return host_only(host_header) in allowed


def origin_ok(origin, host_header):
    """طلبات POST من متصفح تحمل Origin: يجب أن يطابق Host (نفس الموقع)."""
    if not origin:
        return True  # عملاء غير متصفح (curl, الوكيل)
    try:
        return (urlparse(origin).netloc or "").lower() == (host_header or "").strip().lower()
    except Exception:
        return False
