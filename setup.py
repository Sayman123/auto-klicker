"""Setup-Datei zum Weitergeben: enthält die fertige App (Ordner 'payload') und installiert sie mit einem Klick.
Mit --update (so startet die App das Setup bei einem Update): ohne Rückfragen installieren und App neu starten."""
import ctypes
import os
import sys
import time
import traceback
import webbrowser

import install_core

PAYLOAD = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "payload")
VERSION = open(os.path.join(PAYLOAD, "VERSION.txt"), encoding="utf-8").read().strip()
DE = install_core.GERMAN
UPDATE = "--update" in sys.argv
YES, OK_INFO, OK_ERR, YESNO_Q = 6, 0x40, 0x10, 0x24


def box(text, flags):
    return ctypes.windll.user32.MessageBoxW(None, text, f"{install_core.NAME} {VERSION} – Setup", flags | 0x10000)


if not UPDATE and box(
        f"{install_core.NAME} {VERSION} installieren?\n\nDie App kommt auf den Desktop und ins Startmenü. "
        "Entfernen geht jederzeit über Einstellungen → Apps." if DE else
        f"Install {install_core.NAME} {VERSION}?\n\nThe app will be added to your desktop and Start menu. "
        "You can remove it anytime in Settings → Apps.", YESNO_Q) != YES:
    sys.exit()
if not install_core.has_webview2():
    box("Für die App wird die „Microsoft Edge WebView2 Runtime“ benötigt (kostenlos, von Microsoft). "
        "Die Download-Seite öffnet sich jetzt. Danach das Setup einfach nochmal starten." if DE else
        "The app needs the free “Microsoft Edge WebView2 Runtime”. The download page opens now. "
        "Run this setup again afterwards.", OK_INFO)
    webbrowser.open("https://developer.microsoft.com/microsoft-edge/webview2/#download")
    sys.exit()
if UPDATE:
    time.sleep(1.5)  # alte App in Ruhe beenden lassen (Einstellungen werden dabei gespeichert)
try:
    install_core.install(os.path.join(PAYLOAD, "AutoKlicker"), VERSION)
except Exception:
    box(("Installation fehlgeschlagen:\n\n" if DE else "Installation failed:\n\n") + traceback.format_exc(limit=2), OK_ERR)
    sys.exit(1)
if UPDATE or box("Fertig installiert! Jetzt starten?" if DE else "Installed! Start it now?", YESNO_Q) == YES:
    os.startfile(install_core.EXE)
