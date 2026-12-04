# -*- mode: python ; coding: utf-8 -*-
# بديل PyInstaller (أضعف في حماية الشيفرة من Nuitka). onedir لا onefile لتفادي الإنذارات الكاذبة وبطء الإقلاع.
import os
root = os.path.abspath(os.path.join(SPECPATH, ".."))

a = Analysis(
    [os.path.join(root, "packaging", "simmon_app.py")],
    pathex=[root],
    datas=[(os.path.join(root, "packaging", "defaults", "config"), "defaults/config")],
    hiddenimports=["simmon.modems.fake", "simmon.modems.hilink", "simmon.modems.serial_at",
                   "huawei_lte_api.Connection", "huawei_lte_api.Client", "serial", "openpyxl"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="SimMon", console=True)
coll = COLLECT(exe, a.binaries, a.datas, name="SimMon")
