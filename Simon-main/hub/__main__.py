import hashlib
import logging
import os
import sys

from .server import Hub, make_server
from .store import HubDB


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    env = os.environ
    agent = env.get("AGENT_TOKEN", "")
    pw = env.get("VIEW_PASSWORD", "")
    if len(agent) < 24:
        sys.exit("AGENT_TOKEN مطلوب (24 حرفاً على الأقل). ولّده: python -c \"import secrets;print(secrets.token_urlsafe(32))\"")
    if len(pw) < 8:
        sys.exit("VIEW_PASSWORD مطلوب (8 أحرف على الأقل)")
    secret = env.get("SECRET_KEY") or hashlib.sha256(("sm|%s|%s" % (agent, pw)).encode()).hexdigest()
    url = env.get("DATABASE_URL")
    if not url and env.get("RENDER"):
        logging.warning("DATABASE_URL غير مضبوط: SQLite على Render يُمسح عند كل نشر. استخدم PostgreSQL (Neon).")
    path = env.get("HUB_DB", "data/hub.db")
    if not url:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    hub = Hub(HubDB(url=url, path=path), agent, pw, secret)
    port = int(env.get("PORT", "8000"))
    srv = make_server(hub, "0.0.0.0", port)
    print("SimMon hub on :%d (%s)" % (port, "PostgreSQL" if url else "SQLite " + path))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


main()
