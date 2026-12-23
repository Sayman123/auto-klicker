"""Auto-Klicker: Oberfläche in HTML (pywebview / Edge WebView2), Technik (Tasten, Ein/Aus-Taste, Not-Aus) in Python."""
import ctypes
import hashlib
import json
import logging
import math
import os
import platform
import queue
import random
import re
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import winreg
import winsound
from ctypes import wintypes

import webview

VERSION = "1.8.0"
REPO = "Sayman123/auto-klicker"  # GitHub: hier liegen die Releases mit der Setup-Datei
TITLES = {"de": "Auto-Klicker", "en": "Auto Clicker"}
TITLE = TITLES["de"]
LOCK_AFTER = int(os.environ.get("AUTOKLICKER_LOCK", 300))  # Sekunden ohne Benutzung bis zur Sperre (env nur für Tests)

user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
_mutex = kernel32.CreateMutexW(None, False, "AutoKlicker.SingleInstance")
if kernel32.GetLastError() == 183:  # läuft schon: vorhandenes Fenster nach vorne holen
    _hwnd = user32.FindWindowW(None, TITLES["de"]) or user32.FindWindowW(None, TITLES["en"])
    if _hwnd:
        user32.ShowWindow(_hwnd, 9)
        user32.SetForegroundWindow(_hwnd)
    sys.exit()

ctypes.windll.winmm.timeBeginPeriod(1)  # genauere Timer
ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("AutoKlicker")  # eigenes Taskleisten-Icon
FROZEN = getattr(sys, "frozen", False)
HERE = os.path.dirname(sys.executable if FROZEN else os.path.abspath(__file__))
UI = os.path.join(sys._MEIPASS if FROZEN else HERE, "ui")
SETTINGS = os.path.join(HERE, "settings.json")
STATS = os.path.join(HERE, "stats.json")
LOG = os.path.join(HERE, "autoklicker.log")
log = logging.getLogger("autoklicker")
log.setLevel(logging.INFO)
try:
    from logging.handlers import RotatingFileHandler
    _log_file = RotatingFileHandler(LOG, maxBytes=200_000, backupCount=1, encoding="utf-8")
    _log_file.setFormatter(logging.Formatter("%(asctime)s %(levelname)s [%(threadName)s] %(message)s"))
    log.addHandler(_log_file)
    _pw = logging.getLogger("pywebview")  # Fehler aus Oberflächen-Aufrufen landen hier
    _pw.addHandler(_log_file)
    _pw.addFilter(lambda r: r.levelno >= logging.WARNING)
except OSError:
    pass  # ohne Protokoll weiterlaufen
sys.excepthook = lambda t, v, tb: log.critical("Absturz", exc_info=(t, v, tb))
threading.excepthook = lambda a: log.error("Fehler in Thread %s", a.thread and a.thread.name,
                                           exc_info=(a.exc_type, a.exc_value, a.exc_traceback))
log.info("Start %s, Windows %s", VERSION, platform.version())
ESC, LMB = 0x1B, 0x01

KEYS = []  # (label, vk, x, y, w, h) in Einheiten


def row(y, x, items):
    for label, vk, w in items:
        if label:
            KEYS.append((label, vk, x, y, w, 1))
        x += w


def letters(s):
    return [(c, ord(c), 1) for c in s]


# Hauptblock (deutsches Layout)
row(0, 0, [("Esc", 0x1B, 1), (None, 0, 1)] + [(f"F{i}", 0x6F + i, 1) for i in range(1, 5)] + [(None, 0, .5)]
    + [(f"F{i}", 0x6F + i, 1) for i in range(5, 9)] + [(None, 0, .5)] + [(f"F{i}", 0x6F + i, 1) for i in range(9, 13)])
row(1.25, 0, [("^", 0xDC, 1)] + letters("1234567890") + [("ß", 0xDB, 1), ("´", 0xDD, 1), ("⌫", 0x08, 2)])
row(2.25, 0, [("Tab", 0x09, 1.5)] + letters("QWERTZUIOP") + [("Ü", 0xBA, 1), ("+", 0xBB, 1), ("Enter", 0x0D, 1.5)])
row(3.25, 0, [("Caps", 0x14, 1.75)] + letters("ASDFGHJKL") + [("Ö", 0xC0, 1), ("Ä", 0xDE, 1), ("#", 0xBF, 1)])
row(4.25, 0, [("Shift", 0xA0, 1.25), ("<", 0xE2, 1)] + letters("YXCVBNM")
    + [(",", 0xBC, 1), (".", 0xBE, 1), ("-", 0xBD, 1), ("Shift", 0xA1, 2.75)])
row(5.25, 0, [("Strg", 0xA2, 1.5), ("Win", 0x5B, 1.25), ("Alt", 0xA4, 1.25), ("Leertaste", 0x20, 7),
              ("AltGr", 0xA5, 1.25), ("Menü", 0x5D, 1.25), ("Strg", 0xA3, 1.5)])
# Navigation
row(1.25, 15.5, [("Einfg", 0x2D, 1), ("Pos1", 0x24, 1), ("Bild↑", 0x21, 1)])
row(2.25, 15.5, [("Entf", 0x2E, 1), ("Ende", 0x23, 1), ("Bild↓", 0x22, 1)])
row(4.25, 16.5, [("↑", 0x26, 1)])
row(5.25, 15.5, [("←", 0x25, 1), ("↓", 0x28, 1), ("→", 0x27, 1)])
# Ziffernblock
row(1.25, 19, [("Num", 0x90, 1), ("/", 0x6F, 1), ("*", 0x6A, 1), ("-", 0x6D, 1)])
row(2.25, 19, [("7", 0x67, 1), ("8", 0x68, 1), ("9", 0x69, 1)])
row(3.25, 19, [("4", 0x64, 1), ("5", 0x65, 1), ("6", 0x66, 1)])
row(4.25, 19, [("1", 0x61, 1), ("2", 0x62, 1), ("3", 0x63, 1)])
row(5.25, 19, [("0", 0x60, 2), (",", 0x6E, 1)])
KEYS += [("+", 0x6B, 22, 2.25, 1, 2), ("Enter", 0x0D, 22, 4.25, 1, 2)]
MOUSE_KEYS = [("Links", 0x01), ("Rechts", 0x02), ("Mitte", 0x04), ("Seite 1", 0x05), ("Seite 2", 0x06)]

NAMES = {vk: label for label, vk in MOUSE_KEYS}
for k in KEYS:
    NAMES.setdefault(k[1], "Num " + k[0] if 0x60 <= k[1] <= 0x6F else k[0])
NAMES[0x01], NAMES[0x02], NAMES[0x04] = "Linksklick", "Rechtsklick", "Mittelklick"

# Englisches Layout (US-QWERTY): gleiche Tasten-Codes, andere Beschriftung und Anordnung
KEYS_DE, KEYS = KEYS, []
row(0, 0, [("Esc", 0x1B, 1), (None, 0, 1)] + [(f"F{i}", 0x6F + i, 1) for i in range(1, 5)] + [(None, 0, .5)]
    + [(f"F{i}", 0x6F + i, 1) for i in range(5, 9)] + [(None, 0, .5)] + [(f"F{i}", 0x6F + i, 1) for i in range(9, 13)])
row(1.25, 0, [("`", 0xC0, 1)] + letters("1234567890") + [("-", 0xBD, 1), ("=", 0xBB, 1), ("⌫", 0x08, 2)])
row(2.25, 0, [("Tab", 0x09, 1.5)] + letters("QWERTYUIOP") + [("[", 0xDB, 1), ("]", 0xDD, 1), ("\\", 0xDC, 1.5)])
row(3.25, 0, [("Caps", 0x14, 1.75)] + letters("ASDFGHJKL") + [(";", 0xBA, 1), ("'", 0xDE, 1), ("Enter", 0x0D, 2.25)])
row(4.25, 0, [("Shift", 0xA0, 2.25)] + letters("ZXCVBNM") + [(",", 0xBC, 1), (".", 0xBE, 1), ("/", 0xBF, 1), ("Shift", 0xA1, 2.75)])
row(5.25, 0, [("Ctrl", 0xA2, 1.5), ("Win", 0x5B, 1.25), ("Alt", 0xA4, 1.25), ("Space", 0x20, 7),
              ("Alt", 0xA5, 1.25), ("Menu", 0x5D, 1.25), ("Ctrl", 0xA3, 1.5)])
row(1.25, 15.5, [("Ins", 0x2D, 1), ("Home", 0x24, 1), ("PgUp", 0x21, 1)])
row(2.25, 15.5, [("Del", 0x2E, 1), ("End", 0x23, 1), ("PgDn", 0x22, 1)])
row(4.25, 16.5, [("↑", 0x26, 1)])
row(5.25, 15.5, [("←", 0x25, 1), ("↓", 0x28, 1), ("→", 0x27, 1)])
row(1.25, 19, [("Num", 0x90, 1), ("/", 0x6F, 1), ("*", 0x6A, 1), ("-", 0x6D, 1)])
row(2.25, 19, [("7", 0x67, 1), ("8", 0x68, 1), ("9", 0x69, 1)])
row(3.25, 19, [("4", 0x64, 1), ("5", 0x65, 1), ("6", 0x66, 1)])
row(4.25, 19, [("1", 0x61, 1), ("2", 0x62, 1), ("3", 0x63, 1)])
row(5.25, 19, [("0", 0x60, 2), (".", 0x6E, 1)])
KEYS += [("+", 0x6B, 22, 2.25, 1, 2), ("Enter", 0x0D, 22, 4.25, 1, 2)]
KEYS_EN, KEYS = KEYS, KEYS_DE
NAMES_EN = {0x01: "Left click", 0x02: "Right click", 0x04: "Middle click", 0x05: "Side 1", 0x06: "Side 2", 0xA5: "Right Alt"}
for k in KEYS_EN:
    NAMES_EN.setdefault(k[1], "Num " + k[0] if 0x60 <= k[1] <= 0x6F else k[0])
NAMES_EN.update({vk: n for vk, n in ((0xE2, "<"),) if vk not in NAMES_EN})  # nur im deutschen Layout vorhanden
assert set(NAMES_EN) == set(NAMES) and NAMES_EN[0xDB] == "[" and NAMES[0xDB] == "ß"
MOUSE = {0x01: (0x02, 0x04, 0), 0x02: (0x08, 0x10, 0), 0x04: (0x20, 0x40, 0), 0x05: (0x80, 0x100, 1), 0x06: (0x80, 0x100, 2)}
EXTENDED = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E, 0x6F, 0xA3, 0xA5, 0x5B, 0x5D}


presses = 0  # gesendete Drücke seit der letzten Buchung (Statistik)


def send(vk, down):
    global presses
    presses += bool(down)
    if vk in MOUSE:
        flag_down, flag_up, data = MOUSE[vk]
        user32.mouse_event(flag_down if down else flag_up, 0, 0, data, 0)
    else:
        scan, ext = user32.MapVirtualKeyW(vk, 0), (1 if vk in EXTENDED else 0)
        user32.keybd_event(vk, scan, ext if down else ext | 2, 0)


def is_down(vk):
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


def cursor():
    pt = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def timing(rate, jitter_pct, hold_ms):
    """(Abstand, Haltedauer) in ms. Zufall verschiebt den Abstand um ±jitter_pct %."""
    interval = 1000 / rate * (1 + random.uniform(-jitter_pct, jitter_pct) / 100)
    interval = max(2, round(interval))
    return interval, max(1, min(hold_ms, interval // 2))


def hex_rgb(value):
    if isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))
    return None


assert hex_rgb("#3ddc97") == (61, 220, 151) and hex_rgb("rot") is None

# ---------- Einstellungen & Profile ----------
DEFAULTS = {"seq": [0x01], "hotkey": 0x60, "pos": None, "rate": 10, "count": 0, "random": False, "jitter": 20,
            "hold": 25, "seqmode": False, "holdmode": False, "sound": True, "overlay": True, "fixed": False,
            "pxjitter": 0, "stop_after": 0, "start_at": "", "window": ""}
NUMS = {"rate": (1, 1000), "count": (0, 1000000), "jitter": (1, 90), "hold": (1, 5000), "pxjitter": (0, 30),
        "stop_after": (0, 1440)}
BOOLS = ("random", "seqmode", "holdmode", "sound", "overlay", "fixed")
MAX_STEPS, MAX_REC_EVENTS = 200, 60000
REC_SPEEDS = (0.25, 0.5, 1, 2, 5, 10)


def as_int(v, lo, hi):
    return v if isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi else None


def valid_pos(pos):
    return isinstance(pos, list) and len(pos) == 2 and all(as_int(v, -100000, 100000) is not None for v in pos)


def normalize_step(s):
    """Ein Schritt der Abfolge – geprüft, weil Profile auch aus fremden Dateien kommen (Import).
    int = Taste/Maustaste · {"wait": ms} · {"vk": Maustaste, "n": 1-3, "pos": [x, y]?} · {"wheel": ±Rasten}
    · {"combo": [Tasten]} · {"text": "…"} · {"color": "#rrggbb", "pos": [x, y], "tol": %, "timeout": s}
    · {"rec": [...], "dur": ms, "speed": ×, "times": n}
    · {"loop": k, "times": n}: die k Schritte davor insgesamt n-mal ausführen"""
    if as_int(s, 0, 255) is not None:
        return s if s in NAMES and s != ESC else None
    if not isinstance(s, dict):
        return None
    if "wait" in s:
        ms = as_int(s["wait"], 1, 3600000)
        return {"wait": ms} if ms else None
    if "loop" in s:
        k, n = as_int(s["loop"], 1, MAX_STEPS), as_int(s.get("times"), 2, 10000)
        return {"loop": k, "times": n} if k and n else None
    if "color" in s:  # warten, bis an der Stelle diese Farbe erscheint
        if not (hex_rgb(s["color"]) and valid_pos(s.get("pos"))):
            return None
        return {"color": s["color"].lower(), "pos": list(s["pos"]), "tol": as_int(s.get("tol"), 0, 100) if as_int(s.get("tol"), 0, 100) is not None else 10,
                "timeout": as_int(s.get("timeout"), 0, 3600) or 0}
    if "vk" in s:  # Mausklick: einfach/doppelt/dreifach, am Mauszeiger oder an fester Stelle
        if s["vk"] not in MOUSE or ("pos" in s and not valid_pos(s["pos"])):
            return None
        n = as_int(s.get("n"), 1, 3) or 1
        if "pos" not in s and n == 1:
            return s["vk"]
        return {"vk": s["vk"], "n": n, **({"pos": list(s["pos"])} if "pos" in s else {})}
    if "wheel" in s:
        n = as_int(s["wheel"], -50, 50)
        return {"wheel": n} if n else None
    if "combo" in s:  # Tastenkombination, z. B. Strg + C (Maustasten und Esc nicht erlaubt)
        keys = s["combo"] if isinstance(s["combo"], list) else []
        keys = [k for k in dict.fromkeys(keys) if as_int(k, 0, 255) is not None and k in NAMES and k != ESC and k not in MOUSE]
        return {"combo": keys[:4]} if len(keys) >= 2 else None
    if "text" in s:
        text = "".join(ch for ch in str(s["text"]) if ch == "\n" or ch >= " ")[:500]
        return {"text": text} if text else None
    if "rec" in s and isinstance(s["rec"], list) and 0 < len(s["rec"]) <= MAX_REC_EVENTS:
        events, last = [], 0
        for e in s["rec"]:
            if not isinstance(e, list) or not e or as_int(e[0], last, 3600000) is None:
                return None
            if e[1:2] == ["m"] and len(e) == 4 and all(as_int(v, -100000, 100000) is not None for v in e[2:]):
                pass
            elif e[1:2] in (["d"], ["u"]) and len(e) == 5 and e[2] in NAMES and e[2] != ESC \
                    and all(as_int(v, -100000, 100000) is not None for v in e[3:]):
                pass
            else:
                return None
            last = e[0]
            events.append(list(e))
        dur = as_int(s.get("dur"), last, 3600000) or last
        speed = s.get("speed") if s.get("speed") in REC_SPEEDS else 1
        return {"rec": events, "dur": dur, "speed": speed, "times": as_int(s.get("times"), 1, 100) or 1}
    return None


def step_vks(seq):
    """Alle Tasten, die eine Abfolge drückt (die Ein/Aus-Taste darf nicht dabei sein, sonst schaltet sie sich selbst)."""
    vks = set()
    for s in seq:
        if isinstance(s, int):
            vks.add(s)
        elif "vk" in s:
            vks.add(s["vk"])
        elif "combo" in s:
            vks.update(s["combo"])
        elif "rec" in s:
            vks.update(e[2] for e in s["rec"] if e[1] != "m")
    return vks


def is_loop(s):
    return isinstance(s, dict) and "loop" in s


def has_work(seq):
    """Nur Schleifen-Schritte ohne etwas zum Wiederholen würden endlos leer drehen."""
    return any(not is_loop(s) for s in seq)


def next_step(seq, i, left):
    """Position nach Schritt i. left merkt sich je Schleife die übrigen Wiederholungen (auch verschachtelt)."""
    if is_loop(seq[i]):
        start = max(0, i - seq[i]["loop"])
        if has_work(seq[start:i]):
            rest = left.pop(i, seq[i]["times"] - 1)
            if rest > 0:
                left[i] = rest - 1
                return start
    return i + 1


def _run_order(seq):
    i, left, out = 0, {}, []
    while i < len(seq):
        if not is_loop(seq[i]):
            out.append(seq[i])
        i = next_step(seq, i, left)
    return out


assert _run_order([1, 2, {"loop": 1, "times": 3}, 4]) == [1, 2, 2, 2, 4]
assert _run_order([1, 2, {"loop": 1, "times": 2}, {"loop": 3, "times": 2}]) == [1, 2, 2, 1, 2, 2]  # verschachtelt
assert _run_order([{"loop": 5, "times": 9}, 1, {"loop": 9, "times": 2}]) == [1, 1]  # zu weit zurück: ab Anfang


def pressable(s):
    """Schritte, die bei „Einzelne Taste“ erlaubt sind."""
    return isinstance(s, int) or "vk" in s


def normalize(p):
    p = {**DEFAULTS, **(p if isinstance(p, dict) else {})}
    for k, (lo, hi) in NUMS.items():
        try:
            p[k] = min(hi, max(lo, int(float(p[k]))))
        except (TypeError, ValueError, OverflowError):
            p[k] = DEFAULTS[k]
    for k in BOOLS:
        p[k] = bool(p[k])
    seq = [n for s in (p["seq"] if isinstance(p["seq"], list) else []) if (n := normalize_step(s)) is not None]
    if not p["seqmode"]:  # Einzelne Taste: nur ein drückbarer Schritt
        seq = [s for s in seq if pressable(s)][:1] or [LMB]
    p["seq"] = seq[:MAX_STEPS]
    used = step_vks(p["seq"])
    if p["hotkey"] not in NAMES or p["hotkey"] in (ESC, LMB) or p["hotkey"] in used:
        p["hotkey"] = next(v for v in (0x60, 0x61, 0x75, 0x76, 0x77) if v not in used)
    p["pos"] = list(p["pos"]) if valid_pos(p["pos"]) else None
    p["start_at"] = p["start_at"] if isinstance(p["start_at"], str) and re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", p["start_at"]) else ""
    # Programm, in dem geklickt werden darf (nur der Dateiname, "" = überall)
    p["window"] = p["window"] if isinstance(p["window"], str) and re.fullmatch(r'[^\\/:*?"<>|\x00-\x1f]{1,100}', p["window"]) else ""
    return {k: p[k] for k in DEFAULTS}


for _ in range(200):
    _i, _h = timing(10, 30, 25)
    assert 70 <= _i <= 130 and _h == 25
assert timing(1000, 0, 25) == (2, 1)
assert normalize({"rate": "20", "seq": [0x1B], "hotkey": 0x01})["rate"] == 20
assert normalize({"seq": [0x60]})["hotkey"] == 0x61 and normalize({})["seq"] == [LMB]
assert normalize({"seqmode": True, "seq": [0x41, {"wait": 500}, {"vk": 1, "pos": [5, 6]}, {"wait": "x"}, True]})["seq"] == \
    [0x41, {"wait": 500}, {"vk": 1, "n": 1, "pos": [5, 6]}]
assert normalize({"seqmode": True, "seq": [{"rec": [[0, "m", 1, 2], [10, "d", 0x60, 1, 2], [20, "u", 0x60, 1, 2]]}]})["hotkey"] == 0x61
assert normalize_step({"rec": [[5, "m", 1, 2], [3, "m", 1, 2]]}) is None  # Zeit darf nicht rückwärts laufen
assert normalize_step({"rec": [[0, "d", 0x1B, 1, 2]]}) is None  # Esc nie abspielen
assert normalize({"seqmode": False, "seq": [{"wait": 5}, 0x42]})["seq"] == [0x42]
assert normalize_step({"vk": 1, "n": 2}) == {"vk": 1, "n": 2} and normalize_step({"vk": 1}) == 1
assert normalize_step({"combo": [0xA2, 0x43, 0x1B, 0x01]}) == {"combo": [0xA2, 0x43]}
assert normalize_step({"text": "gg\x00\x1b wp"}) == {"text": "gg wp"} and normalize_step({"wheel": 0}) is None
assert normalize_step({"color": "#ABCDEF", "pos": [1, 2]}) == {"color": "#abcdef", "pos": [1, 2], "tol": 10, "timeout": 0}
assert normalize({"seqmode": True, "seq": [{"combo": [0xA2, 0x60]}]})["hotkey"] == 0x61  # Num 0 in Kombi -> andere Ein/Aus-Taste
assert normalize({"start_at": "25:00"})["start_at"] == "" and normalize({"start_at": "18:05"})["start_at"] == "18:05"
assert normalize({"window": "Spiel.exe"})["window"] == "Spiel.exe" and normalize({"window": "C:\\x.exe"})["window"] == ""
assert normalize_step({"loop": 2, "times": 5}) == {"loop": 2, "times": 5} and normalize_step({"loop": 2, "times": 1}) is None
assert NAMES[0x60] == "Num 0" and NAMES[0x41] == "A" and NAMES[0x04] == "Mittelklick"


def load_settings():
    """settings.json lesen; ist sie kaputt, wird sie beiseitegelegt (nie überschrieben) und die Sicherung genommen."""
    for path in (SETTINGS, SETTINGS + ".bak"):
        try:
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
            if not isinstance(d, dict):
                raise ValueError("kein Objekt")
            if path != SETTINGS:
                log.warning("Einstellungen aus der Sicherung wiederhergestellt")
            return d
        except FileNotFoundError:
            continue
        except (OSError, ValueError) as e:
            log.error("%s ist beschädigt: %s", os.path.basename(path), e)
            if path == SETTINGS:
                try:
                    os.replace(SETTINGS, os.path.join(HERE, time.strftime("settings.broken-%Y%m%d-%H%M%S.json")))
                except OSError:
                    pass
    return {}


data = load_settings()
had_settings = bool(data)
if "profiles" not in data:  # Einstellungen aus der allerersten Version übernehmen
    old = {k: v for k, v in data.items() if k in DEFAULTS}
    if "target" in data:
        old["seq"] = [data["target"]]
    data = {**data, "current": "Standard", "profiles": {"Standard": old}}
profiles = {str(name)[:40]: normalize(p) for name, p in (data.get("profiles") or {"Standard": {}}).items()} or {"Standard": normalize({})}
current = data.get("current") if data.get("current") in profiles else next(iter(profiles))
window_pos, mini_pos = data.get("window"), data.get("mini")
seen_version = data.get("seen") if had_settings else VERSION  # Neuinstallation: kein „Was ist neu“
system_lang = "de" if kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x07 else "en"  # Standard: Windows-Sprache
lang = data.get("lang") if data.get("lang") in TITLES else system_lang
accent = data.get("accent") if hex_rgb(data.get("accent")) else "#3ddc97"
rgb_cfg = data.get("rgb")  # wird nach der RGB-Logik geprüft (normalize_rgb)
patterns = data.get("patterns")  # eigene Tastatur-Muster, ebenfalls später geprüft
TEXTS = {
    "running": ("Auto-Klicker läuft  ·  Esc = Not-Aus", "Auto Clicker running  ·  Esc = emergency stop"),
    "paused": ("Pausiert – wartet auf {}  ·  Esc = Not-Aus", "Paused – waiting for {}  ·  Esc = emergency stop"),
    "stopped": ("Gestoppt", "Stopped"), "esc": ("Not-Aus", "Emergency stop"),
    "locked": ("Gesperrt – öffne den Auto-Klicker, um ihn zu entsperren", "Locked – open Auto Clicker to unlock"),
    "countdown": ("Startet in {} …", "Starting in {} …"),
    "pick": ("Klicke auf die gewünschte Stelle  ·  Esc = Abbrechen", "Click the spot you want  ·  Esc = cancel"),
    "rec_wait": ("Aufnahme startet in {} …", "Recording starts in {} …"),
    "rec": ("Aufnahme läuft  ·  Esc = Fertig", "Recording  ·  Esc = done"),
    "rec_done": ("Aufnahme gespeichert", "Recording saved"),
    "time": ("Zeitlimit erreicht – gestoppt", "Time limit reached – stopped"),
    "sched": ("Zeitplan: Klicker gestartet  ·  Esc = Not-Aus", "Schedule: clicker started  ·  Esc = emergency stop"),
    "pick_color": ("Klicke auf die Stelle, deren Farbe abgewartet werden soll  ·  Esc = Abbrechen",
                   "Click the spot whose color should be waited for  ·  Esc = cancel"),
}


def tr(key):
    return TEXTS[key][lang == "en"]


lock = threading.RLock()
stop_evt = threading.Event()
running, done, step, rounds, countdown, run_gen = False, 0, 0, 0, 0, 0
last_use, capture, capture_base, picking, hotkey_was_down = time.monotonic(), False, set(), 0, True
shown_locked, pick_target, recording, mini, whatsnew = False, "fixed", 0, False, None
run_started, last_sched, paused = 0.0, "", False
main = None


def prof():
    return profiles[current]


undo_state = None  # (Profil, Profile vorher, Profile nachher): ein Schritt Rückgängig nach dem Löschen


def undo_begin():
    return current, json.dumps(profiles)


def undo_end(before):
    global undo_state
    undo_state = (*before, json.dumps(profiles))


def write_json(path, content):
    """Erst in eine Hilfsdatei schreiben, dann austauschen: ein Absturz oder Stromausfall lässt nie eine halbe Datei zurück."""
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(content, f, indent=1)
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(path):
            os.replace(path, path + ".bak")  # letzter guter Stand als Sicherung
        os.replace(tmp, path)
    except OSError:
        log.exception("Speichern fehlgeschlagen")
        raise


def save():
    with lock:
        write_json(SETTINGS, {"current": current, "profiles": profiles, "window": window_pos, "mini": mini_pos, "lang": lang,
                              "seen": seen_version, "accent": accent, "rgb": rgb_cfg, "patterns": patterns})


# ---------- Statistik (eigene kleine Datei, damit das Stoppen nie auf das Speichern großer Aufnahmen wartet) ----------
def load_stats():
    def clean(d):
        d = d if isinstance(d, dict) else {}
        return {k: as_int(d.get(k), 0, 10**15) or 0 for k in ("presses", "secs", "runs")}
    for path in (STATS, STATS + ".bak"):
        try:
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
            return {"day": str(d.get("day")), "today": clean(d.get("today")), "total": clean(d.get("total"))}
        except (OSError, ValueError, AttributeError):
            continue
    return {"day": "", "today": clean(None), "total": clean(None)}


stats, stats_lock = load_stats(), threading.Lock()
run_since, new_runs = None, 0  # noch nicht gebucht: Beginn des laufenden Zeitstücks, neue Starts


def pending_stats():
    return {"presses": presses, "secs": round(time.monotonic() - run_since) if run_since else 0, "runs": new_runs}


def book_stats():
    """Offene Drücke und Laufzeit verbuchen und speichern."""
    global presses, run_since, new_runs
    with stats_lock:
        add = pending_stats()
        presses, new_runs, run_since = 0, 0, time.monotonic() if running else None
        if not any(add.values()):
            return
        if stats["day"] != time.strftime("%Y-%m-%d"):
            stats.update(day=time.strftime("%Y-%m-%d"), today=dict.fromkeys(add, 0))
        for part in ("today", "total"):
            for k, v in add.items():
                stats[part][k] += v
        try:
            write_json(STATS, stats)
        except OSError:
            pass  # steht im Protokoll; der Klicker darf daran nicht scheitern


def stats_view():
    add, today = pending_stats(), stats["today"] if stats["day"] == time.strftime("%Y-%m-%d") else {}
    return {"today": {k: today.get(k, 0) + v for k, v in add.items()}, "total": {k: stats["total"][k] + v for k, v in add.items()}}


def is_locked():
    return not running and not countdown and not recording and time.monotonic() - last_use > LOCK_AFTER


def ui_profile(p):
    """Profil für die Oberfläche: Aufnahmen nur als Zusammenfassung (sie zeigt nur Dauer und Anzahl Klicks).
    Die vollen Daten bleiben hier zum Abspielen – sonst gingen bei jedem Status-Update hunderte KB mit."""
    return {**p, "seq": [{**s, "rec": [], "presses": sum(1 for e in s["rec"] if e[1] == "d")}
                         if isinstance(s, dict) and "rec" in s else s for s in p["seq"]]}


def snapshot():
    return {"profiles": list(profiles), "current": current, "p": ui_profile(prof()), "running": running, "done": done, "rounds": rounds,
            "paused": paused, "stats": stats_view(), "locked": is_locked(), "capture": capture, "picking": bool(picking), "countdown": max(0, countdown),
            "lang": lang, "update": update_info, "recording": recording, "mini": mini, "whatsnew": whatsnew,
            "devices": devices, "accent": accent, "rgb": rgb_state, "rgb_cfg": rgb_cfg, "patterns": patterns}


# ---------- Updates über GitHub-Releases ----------
update_info = None  # {"version", "url", "size", "state": available|downloading|error, "progress"}


def vtuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


assert vtuple("v1.10.0") > vtuple("1.9.3") and vtuple("1.3.0") == (1, 3, 0)


def http(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "AutoKlicker-Updater"}), timeout=15)


def check_update():
    """Liefert "update", "latest" oder "error" (offline, GitHub nicht erreichbar …)."""
    global update_info
    try:
        with http(f"https://api.github.com/repos/{REPO}/releases/latest") as r:
            rel = json.load(r)
        if vtuple(rel["tag_name"]) <= vtuple(VERSION):
            return "latest"
        asset = next(a for a in rel["assets"] if a["name"].lower().endswith(".exe") and "setup" in a["name"].lower())
        if not asset["browser_download_url"].startswith(f"https://github.com/{REPO}/releases/download/"):
            return "error"  # nur Dateien aus dem eigenen Repo
        if not update_info or update_info["state"] != "downloading":
            update_info = {"version": rel["tag_name"].lstrip("v"), "url": asset["browser_download_url"],
                           "size": asset["size"], "digest": asset.get("digest"), "state": "available", "progress": 0}
        push()
        return "update"
    except Exception as e:
        log.warning("Update-Prüfung fehlgeschlagen: %r", e)
        return "error"


def load_whatsnew():
    """Nach einem Update einmal zeigen, was neu ist (Text aus dem GitHub-Release, deutsch vor ---, englisch danach)."""
    global whatsnew
    if seen_version == VERSION:
        return
    try:
        with http(f"https://api.github.com/repos/{REPO}/releases/tags/v{VERSION}") as r:
            body = json.load(r).get("body") or ""
    except Exception:
        return  # offline: beim nächsten Start nochmal versuchen
    de, _, en = body.replace("\r\n", "\n").partition("\n---")
    whatsnew = {"version": VERSION, "de": de.strip()[:6000], "en": (en.strip() or de.strip())[:6000]}
    push()


def download_and_install():
    path = os.path.join(tempfile.gettempdir(), f"AutoKlicker-Setup-{update_info['version']}.exe")
    update_info.update(state="downloading", progress=0)
    push()
    try:
        got, last, sha = 0, 0, hashlib.sha256()
        with http(update_info["url"]) as r, open(path, "wb") as f:
            while chunk := r.read(256 * 1024):
                f.write(chunk)
                sha.update(chunk)
                got += len(chunk)
                update_info["progress"] = min(100, got * 100 // update_info["size"])
                if time.monotonic() - last > 0.15:
                    last = time.monotonic()
                    push()
        if got != update_info["size"]:
            raise OSError("Download unvollständig")
        if not update_info["digest"]:
            log.warning("GitHub liefert keine Prüfsumme, nur die Größe geprüft")
        elif update_info["digest"].lower() != "sha256:" + sha.hexdigest():
            raise OSError("Prüfsumme stimmt nicht")
    except Exception:
        log.exception("Update-Download fehlgeschlagen")
        update_info["state"] = "error"
        push()
        return
    set_running(False)
    save()
    subprocess.Popen([path, "--update"], creationflags=0x00000008)  # Setup installiert still und startet die App neu
    main.destroy()


def push():
    if main:
        try:
            main.evaluate_js(f"window.render && window.render({json.dumps(snapshot())})")
        except Exception:  # Fenster wird gerade geschlossen
            pass


# ---------- Einblendung oben am Bildschirm (eigener Tk-Thread, durchklickbar, nimmt keinen Fokus) ----------
class Overlay(threading.Thread):
    COLORS = {"green": "#3ddc97", "red": "#f2555a", "amber": "#f5a524", "muted": "#a3a9b6", "blue": "#6ea8ff"}

    def __init__(self):
        super().__init__(daemon=True)
        self.q = queue.Queue()

    def show(self, text, color, ms=None, force=False):
        if prof()["overlay"] or force:
            self.q.put((text, color, ms))

    def hide(self):
        self.q.put(None)

    def run(self):
        import tkinter as tk
        from tkinter import font as tkfont
        key = "#010203"
        self.tk = root = tk.Tk()
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.configure(bg=key)
        root.attributes("-transparentcolor", key)
        root.withdraw()
        canvas = tk.Canvas(root, bg=key, highlightthickness=0)
        canvas.pack()
        fnt = tkfont.Font(family="Segoe UI Semibold", size=11)
        hide_job = [None]

        def pill(x1, y1, x2, y2, r, **kw):
            pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
                   x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
            canvas.create_polygon(pts, smooth=True, **kw)

        def poll():
            try:
                while True:
                    msg = self.q.get_nowait()
                    if hide_job[0]:
                        root.after_cancel(hide_job[0])
                        hide_job[0] = None
                    if msg is None:
                        root.withdraw()
                        continue
                    text, color, ms = msg
                    w, h = fnt.measure(text) + 64, 44
                    canvas.config(width=w, height=h)
                    canvas.delete("all")
                    pill(1, 1, w - 1, h - 1, 22, fill="#16181d", outline="#2a2e36")
                    canvas.create_oval(20, h / 2 - 5, 30, h / 2 + 5, fill=self.COLORS[color], outline="")
                    canvas.create_text(40, h / 2, text=text, anchor="w", fill="#eceef2", font=fnt)
                    root.geometry(f"{w}x{h}+{(root.winfo_screenwidth() - w) // 2}+18")
                    root.deiconify()
                    hwnd = user32.GetParent(root.winfo_id())
                    style = user32.GetWindowLongW(hwnd, -20)
                    user32.SetWindowLongW(hwnd, -20, style | 0x20 | 0x80000 | 0x80 | 0x08000000)  # durchklickbar
                    if ms:
                        hide_job[0] = root.after(ms, root.withdraw)
            except queue.Empty:
                pass
            root.after(30, poll)

        poll()
        root.mainloop()


overlay = Overlay()


# ---------- Ablauf ----------
def beep(on):
    if prof()["sound"]:
        threading.Thread(target=winsound.Beep, args=(1200 if on else 600, 70), daemon=True).start()


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.c_size_t)]


class INPUT(ctypes.Structure):
    class _U(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]
    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _U)]


def send_unicode(ch_code, up):
    """Ein Zeichen direkt als Unicode tippen – unabhängig vom Tastatur-Layout (ä, ß, @ …)."""
    global presses
    presses += not up
    inp = INPUT(type=1)
    inp.ki = KEYBDINPUT(0, ch_code, 0x0004 | (0x0002 if up else 0), 0, 0)
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


def type_text(text, evt):
    for ch in text:
        if wait_window(evt):
            return True
        if ch == "\n":
            send(0x0D, True)
            send(0x0D, False)
        else:
            raw = ch.encode("utf-16-le")
            for i in range(0, len(raw), 2):  # Zeichen außerhalb der Grundebene (Emoji) bestehen aus zwei Teilen
                code = int.from_bytes(raw[i:i + 2], "little")
                send_unicode(code, False)
                send_unicode(code, True)
        if evt.wait(0.012):
            return True
    return False


def pixel(x, y):
    """Farbe des Bildschirm-Punkts (r, g, b) oder None."""
    hdc = user32.GetDC(0)
    try:
        c = ctypes.windll.gdi32.GetPixel(hdc, x, y)
    finally:
        user32.ReleaseDC(0, hdc)
    return None if c == 0xFFFFFFFF or c < 0 else (c & 0xFF, (c >> 8) & 0xFF, (c >> 16) & 0xFF)


def color_close(a, b, tol_pct):
    return a is not None and max(abs(a[i] - b[i]) for i in range(3)) <= tol_pct * 2.55


assert color_close((100, 100, 100), (110, 95, 100), 5) and not color_close((100, 100, 100), (130, 100, 100), 5)


def wait_color(s, evt):
    """Warten, bis an der Stelle die Farbe erscheint (Toleranz in %). Zeitlimit 0 = beliebig lange. True = gestoppt."""
    target, deadline = hex_rgb(s["color"]), (time.monotonic() + s["timeout"]) if s["timeout"] else None
    while not color_close(pixel(*s["pos"]), target, s["tol"]):
        if deadline and time.monotonic() > deadline:
            return False  # nicht erschienen: einfach weitermachen
        if evt.wait(0.03):
            return True
    return False


def jittered(pos, px):
    """Zufälliger Versatz um bis zu px Pixel (wirkt menschlicher)."""
    if not pos or not px:
        return pos
    a, r = random.uniform(0, 2 * math.pi), px * math.sqrt(random.random())
    return [round(pos[0] + r * math.cos(a)), round(pos[1] + r * math.sin(a))]


# ---------- „Nur in diesem Programm“ ----------
_exe_cache = {}


def exe_of(hwnd):
    """Dateiname des Programms, dem das Fenster gehört ("" wenn unbekannt)."""
    if not hwnd:
        return ""
    core = user32.FindWindowExW(hwnd, None, "Windows.UI.Core.CoreWindow", None)  # Store-Apps stecken in einem Rahmen-Fenster
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(core or hwnd, ctypes.byref(pid))
    key = (hwnd, pid.value)
    if key not in _exe_cache:
        name, buf, size = "", ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
        h = kernel32.OpenProcess(0x1000, False, pid.value)
        if h:
            if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                name = os.path.basename(buf.value)
            kernel32.CloseHandle(h)
        if len(_exe_cache) > 500:
            _exe_cache.clear()
        _exe_cache[key] = name
    return _exe_cache[key]


def window_ok(point=None):
    """Ist das gewählte Programm vorne? Mausklicks treffen das Fenster unter dem Zeiger, darum dort zusätzlich prüfen
    (point = Funktion, weil sich der Zeiger während der Pause bewegt)."""
    want = prof()["window"].lower()
    if not want:
        return True
    return exe_of(user32.GetForegroundWindow()).lower() == want and (
        point is None or exe_of(user32.GetAncestor(user32.WindowFromPoint(wintypes.POINT(*point())), 2)).lower() == want)


def wait_window(evt, point=None, held=()):
    """Pausieren, bis das gewählte Programm wieder vorne ist. Gehaltene Tasten solange loslassen. True = gestoppt."""
    global paused
    if window_ok(point):
        return False
    keys = list(held)
    for vk in keys:
        send(vk, False)
    paused = True
    overlay.show(tr("paused").format(prof()["window"]), "amber")
    push()
    stopped = False
    while not stopped and not window_ok(point):
        stopped = evt.wait(0.05)
    if stopped:
        return True  # set_running räumt „paused“ auf, vielleicht läuft schon der nächste Lauf
    paused = False
    overlay.show(tr("running"), "green")
    push()
    for vk in keys:
        send(vk, True)
    return False


def open_windows():
    """Sichtbare Fenster anderer Programme, eins pro Programm: [{"exe", "title"}]."""
    found, me = {}, os.getpid()

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd, _):
        n, cloaked, pid = user32.GetWindowTextLengthW(hwnd), wintypes.DWORD(), wintypes.DWORD()
        if not n or not user32.IsWindowVisible(hwnd) or user32.GetWindowLongW(hwnd, -20) & 0x80:  # Werkzeugfenster
            return True
        ctypes.windll.dwmapi.DwmGetWindowAttribute(wintypes.HWND(hwnd), 14, ctypes.byref(cloaked), 4)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        cls = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(hwnd, cls, 64)
        if cloaked.value or pid.value == me or cls.value == "Progman":
            return True
        title, exe = ctypes.create_unicode_buffer(n + 1), exe_of(hwnd)
        user32.GetWindowTextW(hwnd, title, n + 1)
        if exe and exe.lower() != "applicationframehost.exe":
            found.setdefault(exe.lower(), {"exe": exe, "title": title.value[:60]})
        return True

    user32.EnumWindows(visit, 0)
    return sorted(found.values(), key=lambda w: w["title"].lower())


def play(events, evt, held, speed=1):
    """Spielt eine Aufnahme ab (Zeitpunkte in ms, schneller/langsamer mit speed). True, wenn gestoppt wurde."""
    start = time.perf_counter()
    for t, kind, *args in events:
        while True:
            if not window_ok():  # Pause verschiebt den Rest der Aufnahme nach hinten
                since = time.perf_counter()
                if wait_window(evt, held=held):
                    return True
                start += time.perf_counter() - since
            delay = start + t / 1000 / speed - time.perf_counter()
            if delay <= 0:
                break
            if evt.wait(min(delay, 0.05) if prof()["window"] else delay):
                return True
        if evt.is_set():
            return True
        if kind == "m":
            user32.SetCursorPos(*args)
            continue
        vk, x, y = args
        if vk in MOUSE:
            user32.SetCursorPos(x, y)
        send(vk, kind == "d")
        (held.add if kind == "d" else held.discard)(vk)
    return False


def engine(gen, evt):
    """gen: Laufnummer. Wird schnell aus- und wieder eingeschaltet, beendet sich der alte Lauf statt doppelt zu drücken."""
    global done, step, rounds
    pushed, booked, held, left = 0, time.monotonic(), set(), {}

    def press(vk, hold):
        send(vk, True)
        held.add(vk)
        stopped = evt.wait(hold / 1000)  # kurz halten, sonst verpassen Spiele den Druck
        send(vk, False)
        held.discard(vk)
        return stopped

    try:
        while running and gen == run_gen:
            p = prof()
            seq = p["seq"]
            if not has_work(seq):
                break
            i = step if step < len(seq) else 0
            s = seq[i]
            if wait_window(evt):
                break
            jitter = p["jitter"] if p["random"] else 0
            interval, hold = timing(p["rate"], jitter, p["hold"])
            gap, stopped = interval - hold, False
            if isinstance(s, int) or "vk" in s:  # Taste oder Mausklick (auch doppelt/dreifach, an fester Stelle)
                vk = s if isinstance(s, int) else s["vk"]
                n = 1 if isinstance(s, int) else s.get("n", 1)
                # Einzelne Taste: „Klickt bei: feste Stelle“. In Abfolgen gibt es dafür eigene Klick-Positions-Schritte.
                pos = s.get("pos") if isinstance(s, dict) else (p["pos"] if vk in MOUSE and p["fixed"] and not p["seqmode"] else None)
                pos = jittered(pos, p["pxjitter"])
                if vk in MOUSE and wait_window(evt, lambda: pos or cursor()):
                    break
                back = cursor() if pos and isinstance(s, int) else None
                for k in range(n):
                    if pos:
                        user32.SetCursorPos(*pos)
                    stopped = press(vk, hold if n == 1 else min(hold, 30)) or (k < n - 1 and evt.wait(0.04))
                    if stopped:
                        break
                if back:
                    user32.SetCursorPos(*back)  # Maus zurück, damit du sie nebenbei benutzen kannst
                done += 1
            elif "loop" in s:
                gap = 0
            elif "wait" in s:
                stopped, gap = evt.wait(s["wait"] / 1000), 0
            elif "wheel" in s:  # einzelne Rasten, damit Spiele jede Raste mitbekommen
                for _ in range(abs(s["wheel"])):
                    if wait_window(evt):
                        stopped = True
                        break
                    user32.mouse_event(0x0800, 0, 0, 120 if s["wheel"] > 0 else -120, 0)
                    if evt.wait(0.015):
                        stopped = True
                        break
                done += 1
            elif "combo" in s:  # nacheinander drücken, gemeinsam halten, rückwärts loslassen
                for vk in s["combo"]:
                    send(vk, True)
                    held.add(vk)
                    stopped = stopped or evt.wait(0.01)
                stopped = evt.wait(hold / 1000) or stopped
                for vk in reversed(s["combo"]):
                    send(vk, False)
                    held.discard(vk)
                done += 1
            elif "text" in s:
                stopped = type_text(s["text"], evt)
                done += 1
            elif "color" in s:
                stopped, gap = wait_color(s, evt), 0
            elif "rec" in s:
                for _ in range(s["times"]):
                    stopped = play(s["rec"], evt, held, s["speed"]) or \
                        evt.wait(max(0, s["dur"] - s["rec"][-1][0]) / 1000 / s["speed"])
                    if stopped:
                        break
                done, gap = done + 1, 0
            if stopped:
                break
            step = next_step(seq, i, left)
            if step >= len(seq):
                step, rounds = 0, rounds + 1
            # Wiederholungen: bei einer Abfolge ganze Durchläufe, bei einer einzelnen Taste einzelne Drücke
            if p["count"] and (rounds if p["seqmode"] else done) >= p["count"] and gen == run_gen:
                set_running(False)
                break
            if time.monotonic() - pushed > 0.1:
                pushed = time.monotonic()
                push()
            if time.monotonic() - booked > 60:  # lange Läufe zwischendurch verbuchen
                booked = time.monotonic()
                book_stats()
            if gap > 0:
                evt.wait(gap / 1000)
    finally:
        for vk in held:  # nichts gedrückt hängen lassen
            send(vk, False)
        book_stats()
        push()


def set_running(on, how=None):
    global running, done, step, rounds, last_use, countdown, stop_evt, run_gen, paused, run_since, new_runs
    with lock:
        countdown = 0
        if on == running or (on and (not has_work(prof()["seq"]) or recording)):
            push()
            return
        running, last_use, paused = on, time.monotonic(), False
        if on:
            run_since, new_runs = run_since or time.monotonic(), new_runs + 1
            done, step, rounds, run_gen = 0, 0, 0, run_gen + 1
            globals()["run_started"] = time.monotonic()
            stop_evt = threading.Event()  # eigenes Signal pro Lauf, der alte Lauf sieht weiter sein gesetztes
            threading.Thread(target=engine, args=(run_gen, stop_evt), daemon=True).start()
            overlay.show(tr("running"), "green")
        else:
            stop_evt.set()
            if how == "esc":
                globals()["esc_flash_at"] = time.monotonic()  # roter Blitz auf der Tastatur (Klicker-Modus)
            overlay.show(tr("esc" if how == "esc" else "time" if how == "time" else "stopped"),
                         "red" if how == "esc" else "muted", 2500 if how == "time" else 1400)
        beep(on)
    push()


def start_with_countdown():
    global countdown
    for n in (3, 2, 1):
        with lock:
            if running or countdown == -1:
                countdown = 0
                push()
                return
            countdown = n
        overlay.show(tr("countdown").format(n), "amber")
        push()
        time.sleep(1)
    if countdown > 0:
        set_running(True)


# ---------- Aufnahme (wie TinyTask): Maus, Klicks und Tasten mit Timing ----------
def recorder():
    """Fragt alle 5 ms Maus und Tasten ab. Esc oder die Ein/Aus-Taste beenden die Aufnahme."""
    global recording
    for n in (3, 2, 1):
        overlay.show(tr("rec_wait").format(n), "red", force=True)
        for _ in range(20):
            time.sleep(0.05)
            if not recording or is_down(ESC):  # Abbruch während des Countdowns
                recording = 0
                return finish_recording([], 0)
    hotkey = prof()["hotkey"]
    vks = [vk for vk in NAMES if vk not in (ESC, hotkey)]
    state = {vk: is_down(vk) for vk in vks}
    ignore = {vk for vk, d in state.items() if d}  # schon gedrückte Tasten erst nach dem Loslassen aufnehmen
    events, t0, last = [], time.perf_counter(), cursor()
    overlay.show(tr("rec"), "red", force=True)
    recording = 2
    push()
    while recording and len(events) < MAX_REC_EVENTS:
        time.sleep(0.005)
        if is_down(ESC) or is_down(hotkey):
            break
        now = int((time.perf_counter() - t0) * 1000)
        pos = cursor()
        if pos != last:
            events.append([now, "m", *pos])
            last = pos
        for vk in vks:
            d = is_down(vk)
            if d != state[vk]:
                state[vk] = d
                if vk in ignore:
                    ignore.discard(vk)
                    continue
                events.append([now, "d" if d else "u", vk, *pos])
    end = int((time.perf_counter() - t0) * 1000)
    down = {}
    for e in events:  # zu jedem Drücken gehört ein Loslassen
        if e[1] != "m":
            down[e[2]] = e[1] == "d"
    events += [[end, "u", vk, *last] for vk, d in down.items() if d]
    finish_recording(events, end)


def finish_recording(events, end):
    global recording, hotkey_was_down
    with lock:
        cancelled = not recording
        recording = 0
        hotkey_was_down = True  # die Ein/Aus-Taste zum Beenden soll nicht gleich starten
        if events and not cancelled:
            p = prof()
            first = events[0][0]  # Leerlauf am Anfang weglassen
            new_step = normalize_step({"rec": [[e[0] - first, *e[1:]] for e in events], "dur": end - first})
            if new_step:
                p["seqmode"] = True
                p["seq"] = (p["seq"] + [new_step])[:MAX_STEPS]
                profiles[current] = normalize(p)
                save()
    overlay.show(tr("rec_done"), "green", 1600, force=True) if events and not cancelled else overlay.hide()
    main.restore()
    push()


# ---------- Geräte erkennen (Marke und Modell von Tastatur und Maus) ----------
VENDORS = {"046D": "Logitech", "1532": "Razer", "1B1C": "Corsair", "1038": "SteelSeries", "0951": "HyperX",
           "045E": "Microsoft", "046A": "Cherry", "0B05": "ASUS", "1E7D": "Roccat", "3434": "Keychron",
           "2516": "Cooler Master", "258A": "Glorious", "320F": "Glorious", "1EA7": "Sharkoon", "3367": "Endgame Gear"}
DEVICE_PS = r"""
$d = @(Get-PnpDevice -Class Keyboard, Mouse -PresentOnly -ErrorAction SilentlyContinue)
if (-not $d) { '[]'; exit }
$par = @{}; Get-PnpDeviceProperty -InstanceId $d.InstanceId -KeyName DEVPKEY_Device_Parent -ErrorAction SilentlyContinue | ForEach-Object { $par[$_.InstanceId] = [string]$_.Data }
$ids = @($par.Values | Where-Object { $_ } | Sort-Object -Unique)
$nm = @{}; if ($ids) { Get-PnpDeviceProperty -InstanceId $ids -KeyName DEVPKEY_Device_BusReportedDeviceDesc -ErrorAction SilentlyContinue | ForEach-Object { $nm[$_.InstanceId] = [string]$_.Data } }
@($d | ForEach-Object {
  $p = $par[$_.InstanceId]
  if (-not $p) { $p = [string](Get-PnpDeviceProperty -InstanceId $_.InstanceId -KeyName DEVPKEY_Device_Parent -ErrorAction SilentlyContinue).Data }
  $n = if ($p) { $nm[$p] } else { $null }
  if ($p -and -not $n) { $n = [string](Get-PnpDeviceProperty -InstanceId $p -KeyName DEVPKEY_Device_BusReportedDeviceDesc -ErrorAction SilentlyContinue).Data; $nm[$p] = $n }
  [pscustomobject]@{ c = [string]$_.Class; id = [string]$_.InstanceId; n = $n }
}) | ConvertTo-Json -Compress
"""


def pick_devices(entries):
    """Aus Windows-Geräteliste je eine Tastatur und eine Maus mit Namen wählen.
    Windows meldet jede Schnittstelle einzeln; Gaming-Geräte haben oft Maus- UND Tastatur-Schnittstellen.
    Darum nach Gerät (Hersteller-/Produkt-ID) gruppieren: die erste Schnittstelle (MI_00) sagt, was es ist."""
    groups = {}
    for e in entries:
        if e.get("n"):
            key = re.search(r"VID_[0-9A-F]{4}&PID_[0-9A-F]{4}", e["id"].upper())
            groups.setdefault(key.group(0) if key else e["id"], []).append(e)
    found = {}
    for items in sorted(groups.values(), key=lambda g: "dock" in g[0]["n"].lower()):  # Ladestationen zuletzt
        name = re.sub(r"\s+(Wireless |USB |Gaming )?(Dongle|Receiver)$", "", items[0]["n"].strip(), flags=re.I)
        low = name.lower()
        primary = next((e for e in items if "MI_00" in e["id"].upper()), items[0])
        kind = "Mouse" if re.search(r"mouse|maus", low) else "Keyboard" if re.search(r"keyboard|tastatur", low) else primary["c"]
        vid = re.search(r"VID_([0-9A-F]{4})", primary["id"].upper())
        brand = VENDORS.get(vid.group(1)) if vid else None
        if brand and brand.lower() not in low and not (brand == "HyperX" and "hp" in low):
            name = f"{brand} {name}"
        found.setdefault(kind, name)
    return {"keyboard": found.get("Keyboard"), "mouse": found.get("Mouse")}


# echte Daten (HyperX-Tastatur mit Maus-Schnittstelle, Razer-Maus mit Tastatur-Schnittstellen und Ladestation)
_sample = [{"c": "Mouse", "id": r"HID\VID_1532&PID_007E&MI_00\x", "n": "Razer Mouse Dock"},
           {"c": "Keyboard", "id": r"HID\VID_1532&PID_007E&MI_01&COL01\x", "n": "Razer Mouse Dock"},
           {"c": "Mouse", "id": r"HID\VID_03F0&PID_0591&MI_01&COL01\x", "n": "HyperX Alloy Origins"},
           {"c": "Keyboard", "id": r"HID\VID_1532&PID_007B&MI_02\x", "n": "Razer Viper Ultimate Dongle"},
           {"c": "Keyboard", "id": r"HID\VID_1532&PID_007B&MI_01&COL01\x", "n": "Razer Viper Ultimate Dongle"},
           {"c": "Keyboard", "id": r"HID\VID_03F0&PID_0591&MI_02\x", "n": "HyperX Alloy Origins"},
           {"c": "Mouse", "id": r"HID\VID_1532&PID_007B&MI_00\x", "n": "Razer Viper Ultimate Dongle"},
           {"c": "Keyboard", "id": r"HID\VID_03F0&PID_0591&MI_00\x", "n": "HyperX Alloy Origins"},
           {"c": "Keyboard", "id": r"HID\VID_1532&PID_007E&MI_02\x", "n": "Razer Mouse Dock"}]
assert pick_devices(_sample) == {"keyboard": "HyperX Alloy Origins", "mouse": "Razer Viper Ultimate"}
assert pick_devices([{"c": "Mouse", "id": r"HID\VID_046D&PID_C08B&MI_00\x", "n": "G502 HERO Gaming Mouse"}])["mouse"] == "Logitech G502 HERO Gaming Mouse"
devices = {"keyboard": None, "mouse": None}


def detect_devices():
    global devices
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", DEVICE_PS], capture_output=True, text=True,
                             timeout=30, creationflags=0x08000000).stdout.strip()
        entries = json.loads(out) if out else []
        devices = pick_devices(entries if isinstance(entries, list) else [entries])
        push()
    except Exception as e:
        log.warning("Geräte-Erkennung fehlgeschlagen: %r", e)  # dann eben ohne Markennamen


# ---------- LED -> Taste (für Muster, Reaktiv-Effekte und Klicker-Modus) ----------
# Feste Tasten direkt, Zeichen-Tasten über den Scancode der US-Position: Windows übersetzt ihn ins aktive Layout,
# so stimmt z. B. Y/Z oder ß auch auf deutschen Tastaturen.
LED_FIXED_VK = {
    "Escape": 0x1B, "Tab": 0x09, "Caps Lock": 0x14, "Left Shift": 0xA0, "Right Shift": 0xA1, "Left Control": 0xA2,
    "Right Control": 0xA3, "Left Windows": 0x5B, "Right Windows": 0x5C, "Left Alt": 0xA4, "Right Alt": 0xA5,
    "Menu": 0x5D, "Space": 0x20, "Enter": 0x0D, "Backspace": 0x08, "Insert": 0x2D, "Delete": 0x2E, "Home": 0x24,
    "End": 0x23, "Page Up": 0x21, "Page Down": 0x22, "Up Arrow": 0x26, "Down Arrow": 0x28, "Left Arrow": 0x25,
    "Right Arrow": 0x27, "Print Screen": 0x2C, "Scroll Lock": 0x91, "Pause/Break": 0x13, "Num Lock": 0x90,
    "Number Pad /": 0x6F, "Number Pad *": 0x6A, "Number Pad -": 0x6D, "Number Pad +": 0x6B, "Number Pad .": 0x6E,
    "Number Pad Enter": 0x0D, **{f"Number Pad {i}": 0x60 + i for i in range(10)}, **{f"F{i}": 0x6F + i for i in range(1, 13)}}
LED_SCANCODE = {"`": 0x29, "-": 0x0C, "=": 0x0D, "[": 0x1A, "]": 0x1B, "\\ (ANSI)": 0x2B, "#": 0x2B, "\\ (ISO)": 0x56,
                ";": 0x27, "'": 0x28, ",": 0x33, ".": 0x34, "/": 0x35,
                **{c: sc for sc, c in enumerate("1234567890", 0x02)}, **{c: sc for sc, c in enumerate("QWERTYUIOP", 0x10)},
                **{c: sc for sc, c in enumerate("ASDFGHJKL", 0x1E)}, **{c: sc for sc, c in enumerate("ZXCVBNM", 0x2C)}}
assert LED_SCANCODE["A"] == 0x1E and LED_SCANCODE["M"] == 0x32 and LED_SCANCODE["0"] == 0x0B


def led_vk(name):
    """OpenRGB-LED-Name ("Key: A") -> Windows-Tastencode im aktiven Layout, sonst None."""
    key = name[5:] if name.startswith("Key: ") else None
    if key in LED_FIXED_VK:
        return LED_FIXED_VK[key]
    if key in LED_SCANCODE:
        return user32.MapVirtualKeyW(LED_SCANCODE[key], 1) or None  # 1 = Scancode -> Tastencode
    return None


# ---------- RGB-Beleuchtung über OpenRGB (SDK-Server, Port 6742) ----------
def parse_controller(d):
    """Gerätedaten aus dem OpenRGB-Protokoll (Version 0) lesen.
    Liefert (öffentlich, intern): Name + LED-Anzahl für die Oberfläche, dazu den aktiven Lichtmodus
    (als Original-Bytes) und die aktuellen Farben, um die Beleuchtung später wiederherzustellen."""
    o = 8  # data_size + type

    def u16():
        nonlocal o
        o += 2
        return struct.unpack_from("<H", d, o - 2)[0]

    def text():
        nonlocal o
        n = u16()
        o += n
        return d[o - n:o].rstrip(b"\0").decode("utf-8", "replace")

    name = text()
    for _ in range(4):  # description, version, serial, location
        text()
    modes = u16()
    active = struct.unpack_from("<i", d, o)[0]
    o += 4
    mode_bytes, mode_per_led = None, False
    for i in range(modes):
        start = o
        text()
        color_mode = struct.unpack_from("<I", d, o + 4 * 8)[0]  # value, flags, speed_min/max, colors_min/max, speed, direction, color_mode
        o += 4 * 9
        n = u16()  # Farben des Modus (erst lesen, dann weiterrücken: o += u16() verliert sonst 2 Bytes)
        o += 4 * n
        if i == active:
            mode_bytes, mode_per_led = d[start:o], color_mode == 1  # 1 = jede LED eigene Farbe
    cells, start = {}, 0  # LED-Nummer -> (Spalte, Reihe) aus den Tasten-Rastern der Zonen
    for _ in range(u16()):  # Zonen
        text()
        leds_count = struct.unpack_from("<I", d, o + 12)[0]
        o += 4 + 12  # type, leds_min, leds_max, leds_count
        n = u16()  # Matrix (Länge in Bytes, inkl. Höhe/Breite)
        if n >= 8:
            h, w = struct.unpack_from("<II", d, o)
            if 8 + 4 * h * w <= n:
                for k, v in enumerate(struct.unpack_from(f"<{h * w}I", d, o + 8)):
                    if v != 0xFFFFFFFF:
                        cells.setdefault(start + v, (k % w, k // w))
        o += n
        start += leds_count
    names = []
    for _ in range(u16()):  # LEDs
        names.append(text())
        o += 4
    colors = u16()
    if o + 4 * colors > len(d):
        raise ValueError("Gerätedaten zu kurz")
    layout = [(led_vk(names[i]) if i < len(names) else None, *cells.get(i, (None, None))) for i in range(colors)]
    raw = {"active": active, "mode": mode_bytes, "per_led": mode_per_led, "colors": d[o:o + 4 * colors], "layout": layout}
    return {"name": name, "leds": colors, "keys": sum(1 for vk, x, y in layout if vk)}, raw


ORGB_PORT = int(os.environ.get("AUTOKLICKER_ORGB_PORT", 6742))  # anderer Port nur für Tests


class OpenRGB:
    def __init__(self):
        self.sock, self.lock, self.devices, self.raw = None, threading.Lock(), [], []
        self.original = {}  # Gerätename -> Beleuchtung vor der ersten Änderung durch die App
        self.direct = set()  # Geräte, die auf dieser Verbindung schon im Direkt-Modus sind

    def timeout(self, seconds):
        """Wartezeit für Antworten von OpenRGB ändern (beim Beenden kürzer)."""
        self.wait = seconds
        if self.sock:
            self.sock.settimeout(seconds)

    def _send(self, dev, pid, data=b""):
        self.sock.sendall(b"ORGB" + struct.pack("<III", dev, pid, len(data)) + data)

    def _read(self, n):
        buf = b""
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                raise OSError("Verbindung getrennt")
            buf += chunk
        return buf

    def _recv(self):
        head = self._read(16)
        if head[:4] != b"ORGB":
            raise OSError("kein OpenRGB")
        size = struct.unpack("<I", head[12:16])[0]
        if size > 4_000_000:
            raise OSError("Antwort zu groß")
        return self._read(size)

    def _close(self):
        try:
            self.sock and self.sock.close()
        finally:
            self.sock, self.direct = None, set()

    def _put(self, i, colors):
        """Farben (r, g, b, 0 je LED) an Gerät i; vorher Original merken und Direkt-Modus setzen."""
        dev = self.devices[i]
        if dev["name"] not in self.original and i < len(self.raw):
            self.original[dev["name"]] = self.raw[i]
        if i not in self.direct:
            self._send(i, 1100)  # Direkt-Modus, damit eigene Farben angenommen werden
            self.direct.add(i)
        n = len(colors) // 4
        self._send(i, 1050, struct.pack("<IH", 6 + 4 * n, n) + colors)

    def send_frames(self, make, skip=()):
        """make(LED-Anzahl) -> Farben. An alle Geräte mit LEDs, außer denen in skip (Namen)."""
        with self.lock:
            try:
                if not self.sock:
                    return False
                for i, dev in enumerate(self.devices):
                    if dev["leds"] and dev["name"] not in skip:
                        layout = self.raw[i].get("layout", []) if i < len(self.raw) else []
                        self._put(i, make(i, dev["leds"], layout))
                return True
            except (OSError, AttributeError, IndexError):
                self._close()
                return False

    def _scan(self, reconnect=True):
        if reconnect or not self.sock:
            self._close()
            self.sock = socket.create_connection(("127.0.0.1", ORGB_PORT), timeout=getattr(self, "wait", 1.5))
            self._send(0, 50, b"Auto-Klicker\0")  # Name des Programms in OpenRGB
        self._send(0, 0)
        count = struct.unpack("<I", self._recv()[:4])[0]
        found, raw = [], []
        for i in range(min(count, 64)):
            self._send(i, 1)
            pub, r = parse_controller(self._recv())
            found.append(pub)
            raw.append(r)
        self.devices, self.raw = found, raw
        return found

    def scan(self):
        """Verbindet sich mit OpenRGB und liest die Geräte. None = OpenRGB läuft nicht (oder SDK-Server aus)."""
        with self.lock:
            try:
                return self._scan()
            except (OSError, ValueError, struct.error):
                self._close()
                self.devices, self.raw = [], []
                return None

    def set_color(self, index, rgb):
        """Ein Gerät (index) oder alle (-1) einfarbig leuchten lassen. rgb = (r, g, b)."""
        with self.lock:
            try:
                for i, dev in enumerate(self.devices):
                    if index in (-1, i) and dev["leds"]:
                        self._put(i, bytes((*rgb, 0)) * dev["leds"])
                return True
            except (OSError, AttributeError):
                self._close()
                return False

    def restore(self):
        """Ursprüngliche Beleuchtung (Modus, Einstellungen, Farben) zurückschreiben. Liefert die Anzahl der Geräte."""
        with self.lock:
            if not self.original:
                return 0
            try:
                try:  # gleiche Verbindung wie die Farbbefehle, damit die Reihenfolge sicher stimmt
                    self._scan(reconnect=False)
                except (OSError, ValueError, struct.error):
                    self._scan()
                # Geräte-Reihenfolge kann sich geändert haben: per Name zuordnen
                done = 0
                for i, dev in enumerate(self.devices):
                    raw = self.original.get(dev["name"])
                    if not raw or not raw["mode"] or raw["active"] < 0:
                        continue
                    mode = raw["mode"]
                    self._send(i, 1101, struct.pack("<Ii", 8 + len(mode), raw["active"]) + mode)  # Modus wie vorher
                    if raw["per_led"] and raw["colors"]:
                        n = len(raw["colors"]) // 4
                        self._send(i, 1050, struct.pack("<IH", 6 + 4 * n, n) + raw["colors"])  # Farben wie vorher
                    done += 1
                self.original, self.direct = {}, set()
                return done
            except (OSError, ValueError, struct.error):
                self._close()
                return -1


openrgb = OpenRGB()

# ---------- OpenRGB automatisch finden, starten und (auf Wunsch) installieren ----------
rgb_state = {"state": "idle", "devices": [], "reason": None, "changed": False, "service": None}
# state: idle|scanning|starting|installing|missing|failed|ok|released
rgb_busy = threading.Lock()
NO_WINDOW = 0x08000000
own_openrgb = None  # nur die OpenRGB-Kopie, die die App selbst gestartet hat (die beendet sie auch wieder)
RGB_DEFAULT = {"on": False, "mode": "static", "color": "#3ddc97", "color2": "#5b9dff", "speed": 5, "off": [],
               "pattern": "", "react": "none", "react_color": "#ffffff", "clicker": False}
RGB_MODES = ("static", "breathe", "wave", "cycle", "twinkle", "gradient", "pattern")


def normalize_rgb(r):
    r = {**RGB_DEFAULT, **(r if isinstance(r, dict) else {})}
    r["on"] = bool(r["on"])
    r["mode"] = r["mode"] if r["mode"] in RGB_MODES else "static"
    for k in ("color", "color2", "react_color"):
        r[k] = r[k].lower() if hex_rgb(r[k]) else RGB_DEFAULT[k]
    r["react"] = r["react"] if r["react"] in ("none", "glow", "ripple") else "none"
    r["clicker"] = bool(r["clicker"])
    r["pattern"] = str(r["pattern"])[:40] if isinstance(r["pattern"], str) else ""
    r["speed"] = as_int(r["speed"], 1, 10) or 5
    r["off"] = [str(n)[:80] for n in r["off"] if isinstance(n, str)][:32] if isinstance(r["off"], list) else []
    return {k: r[k] for k in RGB_DEFAULT}


def find_openrgb():
    """OpenRGB.exe suchen: übliche Ordner, dann Einträge unter „Installierte Apps“."""
    cands = [os.path.join(os.environ.get(v, ""), "OpenRGB", "OpenRGB.exe")
             for v in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432", "LOCALAPPDATA")]
    for root, path in ((winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
                       (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
                       (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall")):
        try:
            with winreg.OpenKey(root, path) as key:
                for i in range(winreg.QueryInfoKey(key)[0]):
                    try:
                        with winreg.OpenKey(key, winreg.EnumKey(key, i)) as sub:
                            if "openrgb" not in str(winreg.QueryValueEx(sub, "DisplayName")[0]).lower():
                                continue
                            for value in ("InstallLocation", "DisplayIcon"):
                                try:
                                    v = str(winreg.QueryValueEx(sub, value)[0]).strip('"').split(",")[0]
                                    cands.append(v if v.lower().endswith(".exe") else os.path.join(v, "OpenRGB.exe"))
                                except OSError:
                                    pass
                    except OSError:
                        pass
        except OSError:
            pass
    return next((c for c in cands if c and os.path.isfile(c) and os.path.basename(c).lower() == "openrgb.exe"), None)


def openrgb_service():
    """Der OpenRGB-Installer richtet einen Windows-Dienst ein. Liefert "running", "stopped" oder None (kein Dienst)."""
    try:
        out = subprocess.run(["sc", "query", "OpenRGB"], capture_output=True, text=True, timeout=5,
                             creationflags=NO_WINDOW).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(r"STATE\s*:\s*(\d)", out)
    return None if not m else "running" if m.group(1) in ("2", "4") else "stopped"


def other_openrgb_running():
    """Läuft OpenRGB schon (Dienst, eigenes Fenster …)? Dann niemals eine zweite Kopie starten – zwei Steuerungen flackern."""
    try:
        out = subprocess.run(["tasklist", "/fi", "imagename eq OpenRGB.exe", "/fo", "csv", "/nh"], capture_output=True,
                             text=True, timeout=5, creationflags=NO_WINDOW).stdout
    except (OSError, subprocess.TimeoutExpired):
        return False
    pids = {int(p) for p in re.findall(r'"OpenRGB\.exe","(\d+)"', out, flags=re.I)}
    if own_openrgb and own_openrgb.poll() is None:
        pids.discard(own_openrgb.pid)
    return bool(pids)


def rgb_update(**kw):
    rgb_state.update(kw)
    push()


def rgb_auto(install=False):
    """Verbinden. Läuft OpenRGB (oder sein Dienst) schon, nur warten – sonst eine eigene, unsichtbare Kopie starten.
    Fehlt OpenRGB, auf Wunsch über winget installieren."""
    global own_openrgb
    if not rgb_busy.acquire(blocking=False):
        return
    try:
        rgb_update(state="scanning", reason=None, service=openrgb_service())
        found = openrgb.scan()
        if found is None:
            exe = find_openrgb()
            if not exe and install:
                rgb_update(state="installing")
                try:  # offizielles Paket aus der winget-Quelle; Windows fragt evtl. nach Administrator-Rechten
                    subprocess.run(["winget", "install", "--id", "OpenRGB.OpenRGB", "--exact", "--silent",
                                    "--accept-source-agreements", "--accept-package-agreements", "--disable-interactivity"],
                                   capture_output=True, timeout=900, creationflags=NO_WINDOW)
                except FileNotFoundError:
                    return rgb_update(state="failed", devices=[], reason="winget")
                except subprocess.TimeoutExpired:
                    return rgb_update(state="failed", devices=[], reason="timeout")
                exe = find_openrgb()
                if not exe:
                    return rgb_update(state="failed", devices=[], reason="install")
                rgb_state["service"] = openrgb_service()
            if not exe:
                return rgb_update(state="missing", devices=[])
            rgb_update(state="starting")
            if rgb_state["service"] != "running" and not other_openrgb_running() and not (own_openrgb and own_openrgb.poll() is None):
                own_openrgb = subprocess.Popen([exe, "--server"], cwd=os.path.dirname(exe), creationflags=NO_WINDOW)
        devices, stable = found or [], 0
        for _ in range(40):  # OpenRGB (oder sein Dienst) braucht etwas: warten, bis die Geräteliste stabil ist
            if devices and stable >= 2:
                break
            time.sleep(1)
            now = openrgb.scan()
            if now is None:
                continue
            stable = stable + 1 if now and len(now) == len(devices) else 0
            devices = now
        if devices or openrgb.scan() is not None:
            rgb_update(state="ok", devices=devices)
            if rgb_cfg["on"]:
                start_effect()  # zuletzt gewählter Effekt läuft weiter
        else:
            rgb_update(state="failed", devices=[], reason="start")
    finally:
        rgb_busy.release()


# ---------- Flüssige Effekte, eigene Muster, Reaktion beim Tippen, Klicker-Modus ----------
effect_stop = threading.Event()
effect_thread = None
esc_flash_at = -99.0  # Zeitpunkt des letzten Not-Aus (für den roten Blitz)
REACTS = ("none", "glow", "ripple")


def hsv(h, v=1.0):
    i, f = int(h * 6) % 6, h * 6 % 1
    q, t = v * (1 - f), v * f
    return [(v, t, 0), (q, v, 0), (0, v, t), (0, q, v), (t, 0, v), (v, 0, q)][i]


def rgb255(c):
    return tuple(round(255 * v) for v in c)


def mix(a, b, k):
    k = min(1.0, max(0.0, k))
    return tuple(round(a[i] + (b[i] - a[i]) * k) for i in range(3))


def scale(c, k):
    return tuple(min(255, max(0, round(v * k))) for v in c)


def normalize_patterns(p):
    """Eigene Muster: Name -> {"base": Grundfarbe, "keys": {Tastencode: Farbe}} (geprüft, Datei könnte kaputt sein)."""
    out = {}
    for name, pat in (p.items() if isinstance(p, dict) else []):
        if not isinstance(pat, dict) or len(out) >= 50:
            continue
        keys = {str(int(k)): v.lower() for k, v in (pat.get("keys") or {}).items()
                if str(k).isdigit() and 0 < int(k) < 256 and hex_rgb(v)} if isinstance(pat.get("keys"), dict) else {}
        out[str(name).strip()[:40] or "Muster"] = {"base": (pat.get("base") if hex_rgb(pat.get("base")) else "#101830").lower(),
                                                    "keys": dict(list(keys.items())[:256])}
    return out


def _preset():
    red, orange, blue = "#ff2d55", "#ff9f0a", "#5b9dff"
    keys = {**{str(ord(c)): red for c in "WASD"}, **{str(v): red for v in (0x25, 0x26, 0x27, 0x28)},
            **{str(ord(c)): orange for c in "12345"}, **{str(v): blue for v in (0x20, 0xA0, 0xA2)}}
    return {"Gaming (WASD)": {"base": "#101830", "keys": keys}}


class FxFrame:
    """Alles, was ein Bild braucht: Zeit, Einstellungen, Tastendrücke, Klicker-Zustand."""

    def __init__(self, t, cfg, presses):
        self.t, self.cfg, self.presses = t, cfg, presses
        self.c1, self.c2 = hex_rgb(cfg["color"]), hex_rgb(cfg["color2"])
        self.rc = hex_rgb(cfg["react_color"])
        pat = patterns.get(cfg["pattern"]) or {"base": cfg["color"], "keys": {}}
        self.pat_base, self.pat = hex_rgb(pat["base"]), {int(k): hex_rgb(v) for k, v in pat["keys"].items()}
        self.base = t * cfg["speed"] * 0.04
        self.breath = 0.12 + 0.88 * (0.5 - 0.5 * math.cos(2 * math.pi * t * cfg["speed"] * 0.07))
        self.clicker = cfg["clicker"] and running
        p = prof()
        self.seq, self.hotkey = (step_vks(p["seq"]), p["hotkey"]) if self.clicker else (set(), None)
        self.accent = hex_rgb(accent)
        self.esc = time.monotonic() - esc_flash_at


def render(fr, layout, n, sparkle):
    """Farben aller LEDs eines Geräts als Bytes (r, g, b, 0). layout[i] = (Tastencode, Spalte, Reihe) oder None-Werte."""
    cfg, mode = fr.cfg, fr.cfg["mode"]
    xs = [x for _, x, _ in layout if x is not None]
    maxx = max(xs) if xs else 0
    now, out = time.monotonic(), bytearray()
    if mode == "twinkle":  # zufällig neue Funken, alte verglimmen
        for i in range(n):
            if i not in sparkle and random.random() < 0.004 * cfg["speed"]:
                sparkle[i] = now
        for i in [i for i, t0 in sparkle.items() if now - t0 > 0.9]:
            del sparkle[i]
    for i in range(n):
        vk, x, y = layout[i] if i < len(layout) else (None, None, None)
        fx = x / maxx if x is not None and maxx else i / max(n - 1, 1)
        if mode == "static":
            c = fr.c1
        elif mode == "breathe":
            c = scale(fr.c1, fr.breath)
        elif mode == "wave":  # Regenbogen läuft über die Tastatur von links nach rechts
            c = rgb255(hsv((fr.base + fx * 0.8) % 1))
        elif mode == "cycle":
            c = rgb255(hsv(fr.base % 1))
        elif mode == "gradient":
            c = mix(fr.c1, fr.c2, 0.5 - 0.5 * math.cos(2 * math.pi * (fx * 0.5 + fr.base * 0.3)))
        elif mode == "twinkle":
            c = scale(fr.c1, 0.15)
            if i in sparkle:
                c = mix(c, fr.c2, 1 - (now - sparkle[i]) / 0.9)
        else:  # pattern
            c = fr.pat.get(vk, fr.pat_base) if vk else fr.pat_base
        if cfg["react"] == "glow" and vk in fr.presses:  # gedrückte Taste leuchtet auf und verblasst
            c = mix(c, fr.rc, 1 - (now - fr.presses[vk]) / 0.7)
        elif cfg["react"] == "ripple" and x is not None:  # Farbring breitet sich von der Taste aus
            for pvk, t0 in fr.presses.items():
                for px, py in fr.positions.get(pvk, ()):
                    age = now - t0
                    d = math.hypot(x - px, (y - py) * 1.1)
                    c = mix(c, fr.rc, max(0.0, 1 - abs(d - age * 16) / 1.6) * max(0.0, 1 - age / 1.1))
        if fr.clicker and vk:  # Klicker läuft: Abfolge-Tasten in Akzentfarbe, Ein/Aus-Taste orange, Rest gedimmt
            c = fr.accent if vk in fr.seq else (245, 165, 36) if vk == fr.hotkey else scale(c, 0.25)
        if cfg["clicker"] and fr.esc < 0.8:
            c = mix(c, (242, 40, 50), 1 - fr.esc / 0.8)  # Not-Aus: alles blitzt rot
        out += bytes((*c, 0))
    return bytes(out)


def effect_loop(stop):
    """~30 Bilder pro Sekunde an alle gewählten Geräte."""
    t0, last_sig, presses, prev_down, sparkles = time.monotonic(), None, {}, set(), {}
    while not stop.is_set():
        now, cfg = time.monotonic(), rgb_cfg
        layouts = [r.get("layout", []) for r in openrgb.raw]
        watch_vks = {vk for lay in layouts for vk, _, _ in lay if vk}
        if cfg["react"] != "none":  # Tastendrücke für die Reaktion erkennen
            down = {vk for vk in watch_vks if is_down(vk)}
            for vk in down - prev_down:
                presses[vk] = now
            prev_down = down
            for vk in [vk for vk, t in presses.items() if now - t > 1.2]:
                del presses[vk]
        fr = FxFrame(now - t0, cfg, presses)
        dynamic = cfg["mode"] not in ("static", "pattern") or presses or (now - esc_flash_at) < 1 or fr.clicker
        sig = json.dumps([cfg, patterns.get(cfg["pattern"]), fr.clicker, sorted(fr.seq)])
        if dynamic or sig != last_sig:
            def make(i, n, layout):
                fr.positions = {}
                for vk, x, y in layout:
                    if vk and x is not None:
                        fr.positions.setdefault(vk, []).append((x, y))
                return render(fr, layout, n, sparkles.setdefault(i, {}))
            if not openrgb.send_frames(make, set(cfg["off"])):
                if openrgb.scan() is None:  # OpenRGB weg
                    rgb_update(state="failed", devices=[], reason="start")
                    return
            last_sig = sig
        stop.wait(max(0.0, 1 / 30 - (time.monotonic() - now)))


rgb_cfg = normalize_rgb(rgb_cfg)
patterns = normalize_patterns(patterns) if isinstance(patterns, dict) else _preset()


def start_effect():
    global effect_thread, effect_stop
    stop_effect(restore=False)
    effect_stop = threading.Event()
    effect_thread = threading.Thread(target=effect_loop, args=(effect_stop,), daemon=True)
    effect_thread.start()
    rgb_update(changed=True)


def stop_effect(restore=True):
    effect_stop.set()
    if effect_thread and effect_thread is not threading.current_thread():
        effect_thread.join(1)
    if restore:
        openrgb.restore()
        rgb_update(changed=bool(openrgb.original))


def release_control():
    """Geräte wieder ihrer eigenen Beleuchtung überlassen: Effekte aus, Original zurück, OpenRGB beenden.
    Den Windows-Dienst stoppen und auf „manuell“ stellen geht nur mit Administrator-Rechten (eine Windows-Abfrage)."""
    global own_openrgb
    stop_effect()
    rgb_cfg["on"] = False
    save()
    openrgb._close()
    if own_openrgb and own_openrgb.poll() is None:
        own_openrgb.terminate()
    own_openrgb = None
    if openrgb_service() == "running":
        ok = ctypes.windll.shell32.ShellExecuteW(None, "runas", "cmd.exe",
                                                 "/c sc stop OpenRGB & sc config OpenRGB start= demand", None, 0)
        if ok <= 32:
            return rgb_update(state="ok", reason="release_denied")
        for _ in range(20):
            time.sleep(0.5)
            if openrgb_service() != "running":
                break
    rgb_update(state="released", devices=[], service=openrgb_service(), changed=False)


# ---------- Tastenüberwachung ----------
def watch():
    """Läuft immer: ein Fehler in einem Durchlauf darf Ein/Aus-Taste und Not-Aus nie lahmlegen."""
    last_err = None
    while True:
        time.sleep(0.01)
        try:
            watch_step()
        except Exception as e:
            if repr(e) != last_err:  # gleicher Fehler alle 10 ms: nur einmal ins Protokoll
                last_err = repr(e)
                log.exception("Fehler in der Überwachung")


def watch_step():
    global hotkey_was_down, picking, capture, capture_base, shown_locked
    if recording:
        return  # die Aufnahme überwacht Esc/Ein-Aus-Taste selbst
    p = prof()
    if is_locked() != shown_locked:
        shown_locked = is_locked()
        push()
    if running and p["stop_after"] and time.monotonic() - run_started >= p["stop_after"] * 60:
        set_running(False, "time")  # Zeitlimit erreicht
    if p["start_at"] and not running and not recording and not picking:
        stamp = time.strftime("%Y-%m-%d ") + p["start_at"]
        if time.strftime("%H:%M") == p["start_at"] and stamp != globals()["last_sched"]:
            globals()["last_sched"] = stamp  # nur einmal pro Tag und Uhrzeit
            set_running(True)
            overlay.show(tr("sched"), "green")
    esc = is_down(ESC)
    if esc and (running or countdown > 0):
        cancel_countdown()
        set_running(False, "esc")
    if capture:  # Ein/Aus-Taste festlegen: erste neu gedrückte Taste nehmen
        if esc:
            capture = False
            push()
            return
        pressed = {vk for vk in NAMES if vk not in (ESC, LMB) and is_down(vk)}
        new = pressed - capture_base
        capture_base = pressed
        if new:
            vk = new.pop()
            if vk not in step_vks(p["seq"]):
                p["hotkey"] = vk
                save()
            capture, hotkey_was_down = False, True
            push()
        return
    if picking:  # Position wählen: erst Maustaste loslassen, dann auf den Zielpunkt klicken
        left = is_down(LMB)
        if esc:
            picking = 0
        elif picking == 1 and not left:
            picking = 2
        elif picking == 2 and left:
            picking = 0
            if pick_target == "fixed":
                p["pos"], p["fixed"] = list(cursor()), True
            elif pick_target == "color":  # Stelle + Farbe merken: diese Farbe wird abgewartet
                x, y = cursor()
                rgb = pixel(x, y) or (0, 0, 0)
                p["seqmode"] = True
                p["seq"] = (p["seq"] + [{"color": "#%02x%02x%02x" % rgb, "pos": [x, y]}])[:MAX_STEPS]
                profiles[current] = normalize(p)
            else:  # neuer Abfolge-Schritt: Linksklick an dieser Stelle
                p["seqmode"] = True
                p["seq"] = (p["seq"] + [{"vk": LMB, "pos": list(cursor())}])[:MAX_STEPS]
                profiles[current] = normalize(p)
            save()
        if not picking:
            overlay.hide()
            push()
            main.restore()
        return
    down = is_down(p["hotkey"])
    if down != hotkey_was_down:
        hotkey_was_down = down
        if down and is_locked():
            overlay.show(tr("locked"), "amber", 2500)
        elif p["holdmode"]:
            set_running(down)
        elif down:
            set_running(not running)


def cancel_countdown():
    global countdown
    with lock:
        if countdown > 0:
            countdown = -1


# ---------- Schnittstelle für die Oberfläche (window.pywebview.api.*) ----------
class Api:
    def init(self):
        def layout(keys):
            return [{"label": l, "vk": vk, "x": x, "y": y, "w": w, "h": h} for l, vk, x, y, w, h in keys]
        return {"keyboards": {"de": layout(KEYS_DE), "en": layout(KEYS_EN)}, "version": VERSION,
                "lock_minutes": LOCK_AFTER // 60, "names": {str(k): v for k, v in NAMES.items()},
                "names_en": {str(k): v for k, v in NAMES_EN.items()}, "state": snapshot()}

    def set_accent(self, value):
        global accent
        if hex_rgb(value):
            accent = value.lower()
            save()
            push()

    def open_openrgb(self):
        import webbrowser
        webbrowser.open("https://openrgb.org/")  # feste Adresse, nichts von der Seite übernommen

    def rgb_auto(self, install=False):
        threading.Thread(target=rgb_auto, args=(bool(install),), daemon=True).start()

    def rgb_scan(self):
        found = openrgb.scan()
        return {"ok": found is not None, "devices": found or []}

    def rgb_set(self, index, value):
        rgb = hex_rgb(value)
        ok = bool(rgb) and isinstance(index, int) and openrgb.set_color(index, rgb)
        if ok:
            rgb_update(changed=bool(openrgb.original))
        return ok

    def rgb_restore(self):
        rgb_cfg["on"] = False
        save()
        stop_effect()
        return 1

    def rgb_effect(self, cfg):
        """Effekt wählen/ändern und starten. cfg: mode, color, speed (Teile reichen)."""
        global rgb_cfg
        if not isinstance(cfg, dict):
            return
        was_on = rgb_cfg["on"]
        rgb_cfg = normalize_rgb({**rgb_cfg, "on": True, **cfg})  # ohne "on": einschalten (Effekt starten)
        save()
        running_fx = effect_thread and effect_thread.is_alive()
        if rgb_cfg["on"] and rgb_state["state"] == "ok" and not running_fx:
            start_effect()
        elif not rgb_cfg["on"] and was_on:
            stop_effect()
        push()

    def rgb_device(self, name, enabled):
        """Gerät mitsteuern oder in Ruhe lassen (z. B. Lüfter)."""
        global rgb_cfg
        off = [n for n in rgb_cfg["off"] if n != name] + ([] if enabled else [str(name)[:80]])
        rgb_cfg = normalize_rgb({**rgb_cfg, "off": off})
        save()
        if effect_thread and effect_thread.is_alive():
            stop_effect()  # ausgenommenes Gerät bekommt seine Beleuchtung zurück
            start_effect()
        push()

    def pattern_save(self, name, pattern):
        """Muster speichern (neu oder überschreiben) und gleich anzeigen."""
        global patterns, rgb_cfg
        name = str(name or "").strip()[:40]
        if not name or not isinstance(pattern, dict):
            return False
        patterns = normalize_patterns({**patterns, name: pattern})
        rgb_cfg = normalize_rgb({**rgb_cfg, "mode": "pattern", "pattern": name})
        save()
        push()
        return True

    def pattern_delete(self, name):
        global patterns, rgb_cfg
        if name in patterns:
            patterns = {k: v for k, v in patterns.items() if k != name}
            if rgb_cfg["pattern"] == name:
                rgb_cfg = normalize_rgb({**rgb_cfg, "pattern": next(iter(patterns), "")})
            save()
            push()

    def rgb_release(self):
        threading.Thread(target=release_control, daemon=True).start()

    def touch(self):
        global last_use
        was = is_locked()
        last_use = time.monotonic()
        if was:
            push()

    def set_lang(self, value):
        global lang
        if value in TITLES and value != lang:
            lang = value
            main.set_title(TITLES[lang])
            save()
            push()
            threading.Thread(target=style_window, daemon=True).start()

    def set(self, key, value):
        if key not in NUMS and key not in BOOLS and key not in ("start_at", "window"):
            return
        with lock:
            p = prof()
            p[key] = value
            profiles[current] = normalize(p)
        if key == "overlay" and not value:
            overlay.hide()
        save()
        push()

    def windows(self):
        return open_windows()

    def key_click(self, vk, button):
        global capture
        if running or recording or vk == ESC or vk not in NAMES:
            return
        p = prof()
        if button == "right" or capture:
            if vk not in step_vks(p["seq"]) and vk != LMB:
                p["hotkey"] = vk
                capture = False
        elif vk != p["hotkey"]:
            p["seq"] = (p["seq"] + [vk])[:MAX_STEPS] if p["seqmode"] else [vk]
        save()
        push()

    def add_wait(self, ms):
        if running or recording:
            return
        with lock:
            p = prof()
            p["seqmode"] = True
            p["seq"] = (p["seq"] + [{"wait": ms}])[:MAX_STEPS]
            profiles[current] = normalize(p)
        save()
        push()

    def add_step(self, raw):
        """Beliebigen Schritt anhängen (Doppelklick, Mausrad, Kombi, Text …) – wird geprüft."""
        if running or recording or (new := normalize_step(raw)) is None:
            return False
        with lock:
            p = prof()
            if is_loop(new) and not has_work(p["seq"]):
                return False  # nichts da, was wiederholt werden könnte
            if p["hotkey"] in step_vks([new]):
                return False  # die Ein/Aus-Taste im Schritt würde den Klicker selbst umschalten
            p["seqmode"] = True
            p["seq"] = (p["seq"] + [new])[:MAX_STEPS]
            profiles[current] = normalize(p)
        save()
        push()
        return True

    def edit_step(self, index, value):
        """Wartezeit ändern (value = ms) oder bei einem Positions-Klick die Maustaste wechseln (value = vk)."""
        if running or recording:
            return
        with lock:
            p = prof()
            if not 0 <= index < len(p["seq"]) or not isinstance(p["seq"][index], dict):
                return
            s = dict(p["seq"][index])
            if isinstance(value, dict):  # mehrere Felder auf einmal (Tempo, Wiederholungen, Toleranz …)
                s.update({k: v for k, v in value.items() if k not in ("rec",)})
            elif "wait" in s:
                s["wait"] = value
            elif "pos" in s:
                s["vk"] = value
            if (n := normalize_step(s)) is not None and p["hotkey"] not in step_vks([n]):
                p["seq"][index] = n
                profiles[current] = normalize(p)
        save()
        push()

    def move_step(self, index, delta):
        if running or recording:
            return
        seq = prof()["seq"]
        j = index + delta
        if 0 <= index < len(seq) and 0 <= j < len(seq):
            for pos, d in ((index, delta), (j, -delta)):  # eine Schleife behält ihren Anfang, wenn sie selbst wandert
                if is_loop(seq[pos]) and not is_loop(seq[index + j - pos]):
                    seq[pos]["loop"] = max(1, min(seq[pos]["loop"], pos) + d)
            seq[index], seq[j] = seq[j], seq[index]
            save()
            push()

    def remove_step(self, index):
        p = prof()
        if not running and not recording and 0 <= index < len(p["seq"]) and (p["seqmode"] or len(p["seq"]) > 1):
            before = undo_begin()
            for i, s in enumerate(p["seq"]):  # Schleifen, in denen der Schritt lag, werden einen kürzer
                if is_loop(s) and i - s["loop"] <= index < i:
                    s["loop"] = max(1, min(s["loop"], i) - 1)
            p["seq"].pop(index)
            undo_end(before)
            save()
            push()
            return True
        return False

    def clear_seq(self):
        if not running and not recording and prof()["seqmode"] and prof()["seq"]:
            before = undo_begin()
            prof()["seq"] = []
            undo_end(before)
            save()
            push()
            return True
        return False

    def undo(self):
        """Letztes Löschen zurücknehmen – nur, wenn sich seitdem nichts an den Profilen geändert hat."""
        global current, undo_state
        with lock:
            if running or recording or not undo_state or json.dumps(profiles) != undo_state[2]:
                return False
            cur, before, _ = undo_state
            profiles.clear()
            profiles.update(json.loads(before))
            current, undo_state = cur, None
        save()
        push()
        return True

    def report(self):
        """Fehlerbericht zum Weiterschicken: Version, System, Protokoll – ohne Profile, ohne Benutzerordner."""
        lines = []
        for path in (LOG + ".1", LOG):
            try:
                with open(path, encoding="utf-8", errors="replace") as f:
                    lines += f.read().splitlines()
            except OSError:
                pass
        text = "\n".join([f"Auto-Klicker {VERSION}", f"Windows {platform.version()} {platform.machine()}",
                          f"Sprache {lang}, {len(profiles)} {'Profil' if len(profiles) == 1 else 'Profile'}, OpenRGB {rgb_state.get('state')}", "",
                          *(lines[-200:] or ["(Protokoll leer)"])])
        return text.replace(os.path.expanduser("~"), "%USERPROFILE%")

    def toggle_run(self):
        self.touch()
        if running:
            set_running(False)
        elif countdown > 0:
            cancel_countdown()
            overlay.hide()
        elif not recording:
            threading.Thread(target=start_with_countdown, daemon=True).start()

    def capture_hotkey(self, on):
        global capture, capture_base
        capture = bool(on) and not running and not recording
        capture_base = {vk for vk in NAMES if is_down(vk)}
        push()

    def record(self, on):
        global recording
        with lock:
            if on and not running and not recording and not picking:
                recording = 1
                threading.Thread(target=recorder, daemon=True).start()
                if not mini:
                    main.minimize()
            elif not on and recording == 1:
                recording = 0  # Abbruch während des Countdowns (der Aufnahme-Thread räumt auf)
        push()

    def check_updates(self):
        return check_update()

    def install_update(self):
        with lock:  # Doppelklick darf nicht zwei Downloads starten
            if not update_info or update_info["state"] not in ("available", "error"):
                return
            update_info["state"] = "downloading"
        threading.Thread(target=download_and_install, daemon=True).start()

    def seen_whatsnew(self):
        global whatsnew, seen_version
        whatsnew, seen_version = None, VERSION
        save()
        push()

    def pick_position(self, target="fixed"):
        global picking, pick_target
        if not running and not recording:
            picking, pick_target = 1, target if target in ("seq", "color") else "fixed"
            overlay.show(tr("pick_color" if target == "color" else "pick"), "blue", force=True)
            main.minimize()
            push()

    def profile(self, action, name=""):
        global current
        name = (name or "").strip()[:40]
        with lock:
            if running:
                set_running(False)
            if action == "switch" and name in profiles:
                current = name
            elif action == "new" and name:
                profiles.setdefault(name, normalize({}))
                current = name
            elif action == "duplicate" and name and name not in profiles:
                profiles[name] = json.loads(json.dumps(prof()))
                current = name
            elif action == "rename" and name and name not in profiles:
                profiles[name] = profiles.pop(current)
                current = name
            elif action == "delete" and len(profiles) > 1:
                before = undo_begin()
                profiles.pop(current)
                current = next(iter(profiles))
                undo_end(before)
            else:
                return False
        save()
        push()
        return True

    def export_profile(self):
        """Profil als .autoklicker-Datei speichern (zum Weitergeben)."""
        safe = re.sub(r'[\\/:*?"<>|]', "_", current) or "Profil"
        path = main.create_file_dialog(webview.FileDialog.SAVE, save_filename=f"{safe}.autoklicker",
                                       file_types=("Auto-Klicker (*.autoklicker)",))
        if not path:
            return "cancel"
        path = path if isinstance(path, str) else path[0]
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"app": "auto-klicker", "format": 1, "name": current, "profile": prof()}, f)
        return "ok"

    def import_profile(self):
        """Profil aus einer Datei laden. Alles wird geprüft (normalize), fremde Dateien sind nicht vertrauenswürdig."""
        global current
        paths = main.create_file_dialog(webview.FileDialog.OPEN, file_types=("Auto-Klicker (*.autoklicker)", "JSON (*.json)"))
        if not paths:
            return {"result": "cancel"}
        try:
            if os.path.getsize(paths[0]) > 8_000_000:
                raise ValueError("zu groß")
            with open(paths[0], encoding="utf-8") as f:
                d = json.load(f)
            if not isinstance(d, dict) or d.get("app") != "auto-klicker" or not isinstance(d.get("profile"), dict):
                raise ValueError("kein Auto-Klicker-Profil")
            p = normalize(d["profile"])
        except (OSError, ValueError, UnicodeDecodeError, RecursionError):
            return {"result": "error"}
        base = (str(d.get("name") or "").strip() or os.path.splitext(os.path.basename(paths[0]))[0])[:34]
        name, n = base, 2
        while name in profiles:
            name, n = f"{base} ({n})", n + 1
        with lock:
            if running:
                set_running(False)
            profiles[name] = p
            current = name
        save()
        push()
        return {"result": "ok", "name": name}

    def set_mini(self, on):
        global mini, window_pos, mini_pos
        on = bool(on)
        if on == mini:
            return
        x, y = main.x, main.y
        if on:
            window_pos, mini = [x, y], True
            main.resize(MINI_SIZE[0], MINI_SIZE[1])
            mx, my = mini_pos if mini_pos and on_screen(*mini_pos) else (x + 20, y + 20)
            main.move(mx, my)
            main.on_top = True
        else:
            mini_pos, mini = [x, y], False
            main.on_top = False
            main.resize(*NORMAL_SIZE)
            if window_pos and on_screen(*window_pos):
                main.move(*window_pos)
        save()
        push()

    def set_pin(self, on):
        if mini:
            main.on_top = bool(on)


NORMAL_SIZE, MINI_SIZE = (1280, 880), (400, 184)


def on_screen(x, y):
    vx, vy, vw, vh = (user32.GetSystemMetrics(i) for i in (76, 77, 78, 79))  # alle Bildschirme zusammen
    return vx <= x <= vx + vw - 200 and vy <= y <= vy + vh - 120


def style_window():
    """Titelleiste in App-Farbe, abgerundete Ecken (Windows 11)."""
    hwnd = 0
    for _ in range(100):  # Fenster ist evtl. noch nicht erzeugt
        hwnd = user32.FindWindowW(None, TITLES[lang])
        if hwnd:
            break
        time.sleep(0.05)
    dwm = ctypes.windll.dwmapi.DwmSetWindowAttribute
    for attr, value in ((20, 1), (35, 0x00130F0E), (36, 0x00B6A9A3), (34, 0x0024201C), (33, 2)):
        dwm(hwnd, attr, ctypes.byref(ctypes.c_int(value)), 4)


closing_started = False


def on_closing():
    """Läuft im Fenster-Thread: hier darf nichts warten (sonst „reagiert nicht“).
    Darum: Position merken, Fenster sofort verstecken, Aufräumen im Hintergrund, Schließen hier abbrechen."""
    global closing_started, window_pos, mini_pos, running
    if closing_started:
        return None
    closing_started, running = True, False
    stop_evt.set()
    try:
        if main.x > -10000:  # nicht minimiert
            if mini:
                mini_pos = [main.x, main.y]
            else:
                window_pos = [main.x, main.y]
        main.hide()
    except Exception:
        pass
    threading.Thread(target=shutdown, daemon=True).start()
    return False


def shutdown():
    """Aufräumen und beenden – spätestens nach 4 Sekunden, auch wenn OpenRGB nicht antwortet."""
    global main, recording
    threading.Timer(4.0, lambda: os._exit(0)).start()  # Notbremse
    recording, main = 0, None  # push() wartet ab jetzt nicht mehr auf das Fenster
    for vk in step_vks(prof()["seq"]):  # nichts darf beim Schließen "gedrückt" hängen bleiben
        if is_down(vk):
            send(vk, False)
    try:
        save()
    except Exception:
        pass  # steht schon im Protokoll
    book_stats()
    try:
        openrgb.timeout(0.6)  # beim Beenden nicht lange auf OpenRGB warten
        stop_effect()  # Effekt aus, Beleuchtung so zurücklassen, wie sie vor der App war
        if own_openrgb and own_openrgb.poll() is None:
            own_openrgb.terminate()  # nur die eigene Kopie, nie den Dienst
    except Exception:
        log.exception("Beim Beenden")
    log.info("Beendet")
    os._exit(0)


def on_start():
    style_window()
    overlay.start()
    threading.Thread(target=watch, daemon=True).start()
    threading.Thread(target=check_update, daemon=True).start()
    threading.Thread(target=load_whatsnew, daemon=True).start()
    threading.Thread(target=detect_devices, daemon=True).start()
    if rgb_cfg["on"]:
        threading.Thread(target=rgb_auto, daemon=True).start()  # gewählter RGB-Effekt läuft beim Start weiter


x, y = window_pos if window_pos and on_screen(*window_pos) else (None, None)
main = webview.create_window(TITLES[lang], url=os.path.join(UI, "index.html"), js_api=Api(), width=NORMAL_SIZE[0],
                             height=NORMAL_SIZE[1], min_size=MINI_SIZE, x=x, y=y, background_color="#0E0F13")
main.events.closing += on_closing
main.events.shown += style_window
webview.start(on_start)
os._exit(0)  # Hintergrund-Threads (Einblendung, Tastenüberwachung) beenden
