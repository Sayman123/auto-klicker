"""Baut die App (AutoKlicker.exe) und die Setup-Datei zum Weitergeben, und installiert die App auf diesem PC.
Braucht einmalig: python -m pip install pyinstaller pywebview pillow
Aufruf: python install.py            -> bauen + hier installieren + Setup-Datei erzeugen
        python install.py --no-local -> nur bauen + Setup-Datei"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

import install_core
import make_icon

SRC = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(tempfile.gettempdir(), "autoklicker-build")
VERSION = re.search(r'VERSION = "(.+?)"', open(os.path.join(SRC, "autoclicker.pyw"), encoding="utf-8").read())[1]
SETUP = os.path.join(SRC, f"AutoKlicker-Setup-{VERSION}.exe")


def pyinstaller(*args):
    r = subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--windowed",
                        "--workpath", os.path.join(BUILD, "work"), "--specpath", BUILD, *args],
                       capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stderr[-3000:])


# 1. Icon + App bauen
shutil.rmtree(BUILD, ignore_errors=True)
os.makedirs(BUILD)
big = make_icon.make()
ico = os.path.join(BUILD, "icon.ico")
big.resize((256, 256), make_icon.Image.LANCZOS).save(ico, sizes=[(s, s) for s in (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)])
big.resize((128, 128), make_icon.Image.LANCZOS).save(os.path.join(SRC, "ui", "logo.png"))
shutil.copy(os.path.join(SRC, "autoclicker.pyw"), os.path.join(BUILD, "autoklicker.py"))
shutil.copytree(os.path.join(SRC, "ui"), os.path.join(BUILD, "ui"))
pyinstaller("--onedir", "--name", "AutoKlicker", "--icon", ico, "--add-data", f"{os.path.join(BUILD, 'ui')};ui",
            "--distpath", os.path.join(BUILD, "dist"), os.path.join(BUILD, "autoklicker.py"))
app_dir = os.path.join(BUILD, "dist", "AutoKlicker")
shutil.copy(ico, app_dir)

# 2. Setup-Datei: eine einzelne .exe, die den App-Ordner enthält
payload = os.path.join(BUILD, "payload")
shutil.copytree(app_dir, os.path.join(payload, "AutoKlicker"))
open(os.path.join(payload, "VERSION.txt"), "w").write(VERSION)
pyinstaller("--onefile", "--name", f"AutoKlicker-Setup-{VERSION}", "--icon", ico, "--add-data", f"{payload};payload",
            "--paths", SRC, "--distpath", SRC, os.path.join(SRC, "setup.py"))
print("Setup-Datei:", SETUP, f"({os.path.getsize(SETUP) // 1024 // 1024} MB)")

# 3. Auf diesem PC installieren
if "--no-local" not in sys.argv:
    links = install_core.install(app_dir, VERSION)
    print("Installiert:", install_core.EXE, "Version", VERSION)
    print("\n".join(links))
