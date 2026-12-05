"""SimMon - مشغّل Windows (غلاف رفيع؛ لا يغيّر منطق البرنامج).

ما يفعله فقط عند التشغيل كبرنامج مُغلَّف (exe):
  1) يحدد مجلد بيانات المستخدم:  %LOCALAPPDATA%\\SimMon   (أو SIMMON_HOME إن وُجد)
  2) ينسخ الإعدادات الافتراضية إليه أول مرة فقط، ولا يستبدل أي ملف موجود.
  3) يجعله مجلد العمل، فتعمل المسارات النسبية الأصلية (config/ و data/simmon.db) كما هي.
  4) بلا أوامر (نقر مزدوج) يشغّل `run` ويفتح اللوحة في المتصفح.
وعند التشغيل من المصدر (بدون SIMMON_HOME) يتصرف البرنامج كما كان تماماً.
"""
import faulthandler
import logging
import logging.handlers
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
import webbrowser

APP_NAME = "SimMon"
COMMANDS = ("run", "simulate", "parse", "sync-check")
PACKAGED = bool(getattr(sys, "frozen", False)) or ("__compiled__" in globals())


def _here():
    return os.path.dirname(os.path.abspath(__file__))


if not PACKAGED:
    sys.path.insert(0, os.path.dirname(_here()))


def data_home():
    env = os.environ.get("SIMMON_HOME")
    if env:
        return os.path.abspath(env)
    if not PACKAGED:
        return None  # تشغيل من المصدر: السلوك الأصلي (المجلد الحالي)
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, APP_NAME)


def defaults_dir():
    cands = [os.path.join(_here(), "defaults", "config")]
    if hasattr(sys, "_MEIPASS"):
        cands.append(os.path.join(sys._MEIPASS, "defaults", "config"))
    cands.append(os.path.join(os.path.dirname(os.path.abspath(sys.executable)), "defaults", "config"))
    cands.append(os.path.join(os.path.dirname(_here()), "config"))
    for c in cands:
        if os.path.isdir(c):
            return c
    return None


def seed_config(src, dst):
    """ينسخ الملفات الناقصة فقط؛ لا يستبدل ملفاً عدّله المستخدم."""
    copied = []
    for root, _dirs, files in os.walk(src):
        rel = os.path.relpath(root, src)
        out = dst if rel == "." else os.path.join(dst, rel)
        os.makedirs(out, exist_ok=True)
        for f in files:
            target = os.path.join(out, f)
            if not os.path.exists(target):
                shutil.copy2(os.path.join(root, f), target)
                copied.append(target)
    return copied


def disable_console_quickedit():
    """Windows: نقرة داخل نافذة الكونسول تفعّل التحديد فتُجمَّد كتابة السجلات (وبالتالي البرنامج كله) حتى Enter.
    نعطّل QuickEdit كي لا يتوقف المودم/المزامنة لو نقر العميل على النافذة."""
    if os.name != "nt":
        return
    try:
        import ctypes
        k = ctypes.windll.kernel32
        h = k.GetStdHandle(-10)  # STD_INPUT_HANDLE
        mode = ctypes.c_uint32()
        if k.GetConsoleMode(h, ctypes.byref(mode)):
            k.SetConsoleMode(h, (mode.value | 0x80) & ~0x40)  # EXTENDED_FLAGS on, QUICK_EDIT off
    except Exception:
        pass


def fix_std_streams():
    for name in ("stdout", "stderr"):
        st = getattr(sys, name, None)
        if st is None:
            setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))
        else:
            try:
                st.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def setup_logging(home):
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    root.addHandler(sh)
    fh = logging.handlers.RotatingFileHandler(
        os.path.join(home, "logs", "simmon.log"), maxBytes=1_000_000, backupCount=5, encoding="utf-8")
    fh.setFormatter(fmt)
    root.addHandler(fh)


def web_endpoint(cfgdir):
    try:
        import yaml
        with open(os.path.join(cfgdir, "settings.yaml"), encoding="utf-8") as f:
            st = yaml.safe_load(f) or {}
    except Exception:
        st = {}
    w = st.get("web") or {}
    host = str(w.get("host") or "127.0.0.1")
    port = int(os.environ.get("SIMMON_PORT") or w.get("port") or 8080)
    if host in ("0.0.0.0", "::", ""):
        host = "127.0.0.1"
    return host, port


def port_open(host, port):
    try:
        with socket.create_connection((host, port), timeout=0.5):
            return True
    except OSError:
        return False


def is_simmon(host, port):
    try:
        import json
        import urllib.request
        with urllib.request.urlopen("http://%s:%s/api/status" % (host, port), timeout=3) as r:
            return "sims" in json.loads(r.read().decode("utf-8", "replace"))
    except Exception:
        return False


def pick_port(host, preferred):
    """المنفذ المفضّل إن كان فارغاً، وإلا أي منفذ فارغ يختاره النظام (فلا يتعطل البرنامج بسبب منفذ مشغول)."""
    if not port_open(host, preferred):
        return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sk:
        sk.bind((host, 0))
        return sk.getsockname()[1]


def port_file(home):
    return os.path.join(home or os.getcwd(), "web.port")


def running_port(home, host, cfg_port):
    """منفذ نسخة SimMon العاملة حالياً (إن وُجدت)."""
    cands = []
    try:
        with open(port_file(home), encoding="utf-8") as f:
            cands.append(int(f.read().strip()))
    except Exception:
        pass
    cands.append(cfg_port)
    for pt in cands:
        if port_open(host, pt) and is_simmon(host, pt):
            return pt
    return None


def find_app_browser():
    """Edge أو Chrome لفتح اللوحة كنافذة تطبيق (بلا شريط عنوان ولا تبويبات)."""
    if os.name != "nt":
        return None
    for var in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        base = os.environ.get(var)
        if base:
            for rel in (("Microsoft", "Edge", "Application", "msedge.exe"),
                        ("Google", "Chrome", "Application", "chrome.exe")):
                c = os.path.join(base, *rel)
                if os.path.isfile(c):
                    return c
    return shutil.which("msedge") or shutil.which("chrome")


def open_app_window(url, home):
    if os.environ.get("SIMMON_NO_BROWSER"):
        return
    exe = find_app_browser()
    if exe:
        try:
            prof = os.path.join(home or os.getcwd(), "appwindow")
            subprocess.Popen([exe, "--app=" + url, "--user-data-dir=" + prof, "--no-first-run",
                              "--no-default-browser-check", "--window-size=1100,780"])
            return
        except Exception:
            logging.getLogger("simmon.launcher").exception("تعذّر فتح نافذة التطبيق؛ سنستخدم المتصفح")
    webbrowser.open(url)


def open_window_when_ready(host, port, home):
    if os.environ.get("SIMMON_NO_BROWSER"):
        return

    def _w():
        for _ in range(120):
            if port_open(host, port):
                open_app_window("http://%s:%s/" % (host, port), home)
                return
            time.sleep(0.5)
    threading.Thread(target=_w, daemon=True).start()


_DIAG_FILE = None  # يبقى مفتوحاً طوال التشغيل كي يكتب faulthandler فيه


def start_diagnostics(home, host, port):
    """يكتب logs/startup.log من أول لحظة، ويسجّل أي تجمّد: إن لم يستجب الخادم خلال 30 ثانية
    تُكتب في الملف حالة كل الخيوط (أين علق البرنامج بالضبط)."""
    global _DIAG_FILE
    try:
        _DIAG_FILE = open(os.path.join(home, "logs", "startup.log"), "a", encoding="utf-8", buffering=1)
        _DIAG_FILE.write("\n===== %s بدء SimMon | exe=%s | cwd=%s | python=%s =====\n" % (
            time.strftime("%Y-%m-%d %H:%M:%S"), sys.executable, os.getcwd(), sys.version.split()[0]))
        faulthandler.enable(file=_DIAG_FILE, all_threads=True)
        faulthandler.dump_traceback_later(30, repeat=False, file=_DIAG_FILE)
    except Exception:
        return

    def _watch():
        import urllib.request
        t0 = time.time()
        while time.time() - t0 < 30:
            try:
                with urllib.request.urlopen("http://%s:%s/api/status" % (host, port), timeout=2) as r:
                    if r.status == 200:
                        _DIAG_FILE.write("%s الخادم يستجيب بعد %.1f ثانية\n" % (time.strftime("%H:%M:%S"), time.time() - t0))
                        faulthandler.cancel_dump_traceback_later()
                        return
            except Exception as e:
                _DIAG_FILE.write("%s انتظار الخادم: %s\n" % (time.strftime("%H:%M:%S"), type(e).__name__))
            time.sleep(2)
        _DIAG_FILE.write("%s الخادم لا يستجيب بعد 30 ثانية (انظر حالة الخيوط أدناه)\n" % time.strftime("%H:%M:%S"))
    threading.Thread(target=_watch, daemon=True).start()


def error_box(text):
    """نافذة خطأ ظاهرة (الكونسول قد تُغلق قبل أن يقرأها العميل)."""
    if os.name != "nt":
        return
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, text, "SimMon", 0x10)
    except Exception:
        pass


def run():
    disable_console_quickedit()
    fix_std_streams()
    args = sys.argv[1:]
    launched_plain = not args
    home = data_home()
    cfgdir = "config"
    if home:
        for sub in ("config", "data", "logs"):
            os.makedirs(os.path.join(home, sub), exist_ok=True)
        src = defaults_dir()
        if src:
            seed_config(src, os.path.join(home, "config"))
        os.chdir(home)
        setup_logging(home)
        cfgdir = os.path.join(home, "config")
        logging.getLogger("simmon.launcher").info("بدء التشغيل | البيانات: %s", home)
        if "--config" not in args:
            args = ["--config", cfgdir] + args
    if not any(a in COMMANDS for a in args):
        args = args + ["run"]

    if launched_plain:
        host, cfg_port = web_endpoint(cfgdir)
        live = running_port(home, host, cfg_port)
        if live:
            print("SimMon يعمل بالفعل — فتح النافذة.")
            open_app_window("http://%s:%s/" % (host, live), home)
            return 0
        port = pick_port(host, cfg_port)
        if port != cfg_port:
            logging.getLogger("simmon.launcher").warning(
                "المنفذ %s مشغول ببرنامج آخر؛ استُخدم المنفذ %s تلقائياً", cfg_port, port)
        os.environ["SIMMON_PORT"] = str(port)
        try:
            with open(port_file(home), "w", encoding="utf-8") as f:
                f.write(str(port))
        except Exception:
            pass
        if home:
            start_diagnostics(home, host, port)
        open_window_when_ready(host, port, home)
    elif home:
        start_diagnostics(home, *web_endpoint(cfgdir))

    sys.argv = [sys.argv[0]] + args
    from simmon.__main__ import main as app_main
    app_main()
    return 0


def main():
    try:
        return run()
    except SystemExit:
        raise
    except KeyboardInterrupt:
        return 0
    except BaseException:
        tb = traceback.format_exc()
        logging.getLogger("simmon.launcher").error(tb)
        print(tb)
        h = data_home()
        error_box("حدث خطأ أثناء تشغيل SimMon:\n\n%s\n\nالسجل: %s" % (
            tb.strip().splitlines()[-1], os.path.join(h, "logs") if h else "logs"))
        if PACKAGED and sys.stdin is not None and sys.stdin.isatty():
            try:
                input("حدث خطأ. اضغط Enter للإغلاق...")
            except Exception:
                pass
        return 1


if __name__ == "__main__":
    sys.exit(main())
