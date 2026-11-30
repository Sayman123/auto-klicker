"""Auto-Klicker: Oberfläche in HTML (pywebview / Edge WebView2), Technik (Tasten, Ein/Aus-Taste, Not-Aus) in Python."""
import ctypes
import json
import os
import queue
import random
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import winsound
from ctypes import wintypes

import webview

VERSION = "1.3.1"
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
MOUSE = {0x01: (0x02, 0x04, 0), 0x02: (0x08, 0x10, 0), 0x04: (0x20, 0x40, 0), 0x05: (0x80, 0x100, 1), 0x06: (0x80, 0x100, 2)}
EXTENDED = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E, 0x6F, 0xA3, 0xA5, 0x5B, 0x5D}


def send(vk, down):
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


# ---------- Einstellungen & Profile ----------
DEFAULTS = {"seq": [0x01], "hotkey": 0x60, "pos": None, "rate": 10, "count": 0, "random": False, "jitter": 20,
            "hold": 25, "seqmode": False, "holdmode": False, "sound": True, "overlay": True, "fixed": False}
NUMS = {"rate": (1, 1000), "count": (0, 1000000), "jitter": (1, 90), "hold": (1, 5000)}
BOOLS = ("random", "seqmode", "holdmode", "sound", "overlay", "fixed")


def normalize(p):
    p = {**DEFAULTS, **(p or {})}
    for k, (lo, hi) in NUMS.items():
        try:
            p[k] = min(hi, max(lo, int(float(p[k]))))
        except (TypeError, ValueError):
            p[k] = DEFAULTS[k]
    for k in BOOLS:
        p[k] = bool(p[k])
    seq = p["seq"] if isinstance(p["seq"], list) else []
    p["seq"] = [v for v in seq if v in NAMES and v != ESC][:30] or ([] if p["seqmode"] else [LMB])
    if p["hotkey"] not in NAMES or p["hotkey"] in (ESC, LMB) or p["hotkey"] in p["seq"]:
        p["hotkey"] = next(v for v in (0x60, 0x61, 0x75) if v not in p["seq"])
    pos = p["pos"]
    p["pos"] = pos if isinstance(pos, list) and len(pos) == 2 and all(isinstance(v, int) for v in pos) else None
    return p


for _ in range(200):
    _i, _h = timing(10, 30, 25)
    assert 70 <= _i <= 130 and _h == 25
assert timing(1000, 0, 25) == (2, 1)
assert normalize({"rate": "20", "seq": [0x1B], "hotkey": 0x01})["rate"] == 20
assert normalize({"seq": [0x60]})["hotkey"] == 0x61 and normalize({})["seq"] == [LMB]
assert NAMES[0x60] == "Num 0" and NAMES[0x41] == "A" and NAMES[0x04] == "Mittelklick"

try:
    with open(SETTINGS, encoding="utf-8") as f:
        data = json.load(f)
except (OSError, ValueError):
    data = {}
if "profiles" not in data:  # Einstellungen aus der allerersten Version übernehmen
    old = {k: v for k, v in data.items() if k in DEFAULTS}
    if "target" in data:
        old["seq"] = [data["target"]]
    data = {"current": "Standard", "profiles": {"Standard": old}}
profiles = {name: normalize(p) for name, p in (data.get("profiles") or {"Standard": {}}).items()}
current = data.get("current") if data.get("current") in profiles else next(iter(profiles))
window_pos = data.get("window")
system_lang = "de" if kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x07 else "en"  # Standard: Windows-Sprache
lang = data.get("lang") if data.get("lang") in TITLES else system_lang
TEXTS = {
    "running": ("Auto-Klicker läuft  ·  Esc = Not-Aus", "Auto Clicker running  ·  Esc = emergency stop"),
    "stopped": ("Gestoppt", "Stopped"), "esc": ("Not-Aus", "Emergency stop"),
    "locked": ("Gesperrt – öffne den Auto-Klicker, um ihn zu entsperren", "Locked – open Auto Clicker to unlock"),
    "countdown": ("Startet in {} …", "Starting in {} …"),
    "pick": ("Klicke auf die gewünschte Stelle  ·  Esc = Abbrechen", "Click the spot you want  ·  Esc = cancel"),
}


def tr(key):
    return TEXTS[key][lang == "en"]

lock = threading.RLock()
stop_evt = threading.Event()
running, done, step, countdown, run_gen = False, 0, 0, 0, 0
last_use, capture, capture_base, picking, hotkey_was_down = time.monotonic(), False, set(), 0, True
shown_locked = False
main = None


def prof():
    return profiles[current]


def save():
    with lock, open(SETTINGS, "w", encoding="utf-8") as f:
        json.dump({"current": current, "profiles": profiles, "window": window_pos, "lang": lang}, f, indent=1)


def is_locked():
    return not running and not countdown and time.monotonic() - last_use > LOCK_AFTER


def snapshot():
    return {"profiles": list(profiles), "current": current, "p": prof(), "running": running, "done": done,
            "locked": is_locked(), "capture": capture, "picking": bool(picking), "countdown": max(0, countdown), "lang": lang,
            "update": update_info}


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
                           "size": asset["size"], "state": "available", "progress": 0}
        push()
        return "update"
    except Exception:
        return "error"


def download_and_install():
    path = os.path.join(tempfile.gettempdir(), f"AutoKlicker-Setup-{update_info['version']}.exe")
    update_info.update(state="downloading", progress=0)
    push()
    try:
        got, last = 0, 0
        with http(update_info["url"]) as r, open(path, "wb") as f:
            while chunk := r.read(256 * 1024):
                f.write(chunk)
                got += len(chunk)
                update_info["progress"] = min(100, got * 100 // update_info["size"])
                if time.monotonic() - last > 0.15:
                    last = time.monotonic()
                    push()
        if got != update_info["size"]:
            raise OSError("Download unvollständig")
    except Exception:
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

    def show(self, text, color, ms=None):
        if prof()["overlay"] or color == "blue":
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


def engine(gen, evt):
    """gen: Laufnummer. Wird schnell aus- und wieder eingeschaltet, beendet sich der alte Lauf statt doppelt zu drücken."""
    global done, step
    pushed = 0
    while running and gen == run_gen:
        p = prof()
        if not p["seq"]:
            break
        jitter = p["jitter"] if p["random"] else 0
        interval, hold = timing(p["rate"], jitter, p["hold"])
        vk = p["seq"][step % len(p["seq"])]
        step += 1
        back = None
        if vk in MOUSE and p["fixed"] and p["pos"]:
            back = cursor()
            user32.SetCursorPos(*p["pos"])
        send(vk, True)
        evt.wait(hold / 1000)  # kurz halten, sonst verpassen Spiele den Druck
        if back:
            user32.SetCursorPos(*p["pos"])
        send(vk, False)
        if back:
            user32.SetCursorPos(*back)  # Maus zurück, damit du sie nebenbei benutzen kannst
        done += 1
        if p["count"] and done >= p["count"] and gen == run_gen:
            set_running(False)
            break
        if time.monotonic() - pushed > 0.1:
            pushed = time.monotonic()
            push()
        evt.wait(max(0, interval - hold) / 1000)


def set_running(on, how=None):
    global running, done, step, last_use, countdown, stop_evt, run_gen
    with lock:
        countdown = 0
        if on == running or (on and not prof()["seq"]):
            push()
            return
        running, last_use = on, time.monotonic()
        if on:
            done, step, run_gen = 0, 0, run_gen + 1
            stop_evt = threading.Event()  # eigenes Signal pro Lauf, der alte Lauf sieht weiter sein gesetztes
            threading.Thread(target=engine, args=(run_gen, stop_evt), daemon=True).start()
            overlay.show(tr("running"), "green")
        else:
            stop_evt.set()
            overlay.show(tr("esc" if how == "esc" else "stopped"), "red" if how == "esc" else "muted", 1400)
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


def watch():
    """Läuft immer: ein Fehler in einem Durchlauf darf Ein/Aus-Taste und Not-Aus nie lahmlegen."""
    while True:
        time.sleep(0.01)
        try:
            watch_step()
        except Exception:
            pass


def watch_step():
    global hotkey_was_down, picking, capture, capture_base, shown_locked
    p = prof()
    if is_locked() != shown_locked:
        shown_locked = is_locked()
        push()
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
            if vk not in p["seq"]:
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
            p["pos"], p["fixed"] = list(cursor()), True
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
        keyboard = [{"label": l, "vk": vk, "x": x, "y": y, "w": w, "h": h} for l, vk, x, y, w, h in KEYS]
        mouse = [{"label": l, "vk": vk} for l, vk in MOUSE_KEYS]
        return {"keyboard": keyboard, "mouse": mouse, "version": VERSION, "lock_minutes": LOCK_AFTER // 60,
                "names": {str(k): v for k, v in NAMES.items()}, "state": snapshot()}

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
        if key not in NUMS and key not in BOOLS:
            return
        with lock:
            p = prof()
            p[key] = value
            if key == "seqmode" and not value:
                p["seq"] = p["seq"][:1]
            profiles[current] = normalize(p)
        if key == "overlay" and not value:
            overlay.hide()
        save()
        push()

    def key_click(self, vk, button):
        global capture
        if running or vk == ESC or vk not in NAMES:
            return
        p = prof()
        if button == "right" or capture:
            if vk not in p["seq"] and vk != LMB:
                p["hotkey"] = vk
                capture = False
        elif vk != p["hotkey"]:
            p["seq"] = (p["seq"] + [vk])[:30] if p["seqmode"] else [vk]
        save()
        push()

    def remove_step(self, index):
        p = prof()
        if not running and 0 <= index < len(p["seq"]) and (p["seqmode"] or len(p["seq"]) > 1):
            p["seq"].pop(index)
            save()
            push()

    def clear_seq(self):
        if not running and prof()["seqmode"]:
            prof()["seq"] = []
            save()
            push()

    def toggle_run(self):
        self.touch()
        if running:
            set_running(False)
        elif countdown > 0:
            cancel_countdown()
            overlay.hide()
        else:
            threading.Thread(target=start_with_countdown, daemon=True).start()

    def capture_hotkey(self, on):
        global capture, capture_base
        capture = bool(on) and not running
        capture_base = {vk for vk in NAMES if is_down(vk)}
        push()

    def check_updates(self):
        return check_update()

    def install_update(self):
        with lock:  # Doppelklick darf nicht zwei Downloads starten
            if not update_info or update_info["state"] not in ("available", "error"):
                return
            update_info["state"] = "downloading"
        threading.Thread(target=download_and_install, daemon=True).start()

    def pick_position(self):
        global picking
        if not running:
            picking = 1
            overlay.show(tr("pick"), "blue")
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
                profiles.pop(current)
                current = next(iter(profiles))
            else:
                return False
        save()
        push()
        return True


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


def on_closing():
    global window_pos, running
    running = False
    stop_evt.set()
    for vk in prof()["seq"]:  # nichts darf beim Schließen "gedrückt" hängen bleiben
        if is_down(vk):
            send(vk, False)
    try:
        if main.x > -10000:  # nicht minimiert
            window_pos = [main.x, main.y]
    except Exception:
        pass
    save()


def on_start():
    style_window()
    overlay.start()
    threading.Thread(target=watch, daemon=True).start()
    threading.Thread(target=check_update, daemon=True).start()


vx, vy, vw, vh = (user32.GetSystemMetrics(i) for i in (76, 77, 78, 79))  # alle Bildschirme zusammen
x, y = window_pos if window_pos and vx <= window_pos[0] <= vx + vw - 200 and vy <= window_pos[1] <= vy + vh - 120 \
    else (None, None)
main = webview.create_window(TITLES[lang], url=os.path.join(UI, "index.html"), js_api=Api(), width=1280, height=880,
                             min_size=(1120, 780), x=x, y=y, background_color="#0E0F13")
main.events.closing += on_closing
main.events.shown += style_window
webview.start(on_start)
os._exit(0)  # Hintergrund-Threads (Einblendung, Tastenüberwachung) beenden
