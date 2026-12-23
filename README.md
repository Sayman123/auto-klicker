<p align="center">
  <img src="ui/logo.png" width="96" alt="Auto-Klicker">
</p>

<h1 align="center">Auto-Klicker</h1>

<p align="center">
  Drückt automatisch Tasten und Maustasten – mit Abfolgen, Aufnahmen wie TinyTask, Zeitplan, RGB-Beleuchtung und Not-Aus.<br><br>
  <a href="https://github.com/Sayman123/auto-klicker/releases/latest"><img src="https://img.shields.io/github/v/release/Sayman123/auto-klicker?label=Version&color=3ddc97" alt="Version"></a>
  <a href="https://github.com/Sayman123/auto-klicker/releases"><img src="https://img.shields.io/github/downloads/Sayman123/auto-klicker/total?label=Downloads&color=5b9dff" alt="Downloads"></a>
  <img src="https://img.shields.io/badge/Windows-10%20%7C%2011-a78bfa" alt="Windows 10 | 11"><br><br>
  <a href="https://github.com/Sayman123/auto-klicker/releases/latest"><b>⬇ Neueste Version herunterladen</b></a>
  &nbsp;·&nbsp; <a href="#english">English</a>
</p>

![Auto-Klicker: Klicker-Tab mit Abfolge](docs/screenshot.png)

## Installieren

1. Unter [**Releases**](https://github.com/Sayman123/auto-klicker/releases/latest) die Datei `AutoKlicker-Setup-x.y.z.exe` herunterladen.
2. Doppelklick → **Ja** → fertig. Die App liegt danach auf dem Desktop und im Startmenü.
3. Windows zeigt evtl. *„Der Computer wurde durch Windows geschützt“* – die Datei ist nur nicht kostenpflichtig
   signiert. Auf **Weitere Informationen → Trotzdem ausführen** klicken.

**Updates:** Die App prüft beim Start (oder über **„Nach Updates suchen“** unten links), ob es eine neue Version gibt.
Ein Klick auf **„Jetzt aktualisieren“** genügt – Einstellungen und Profile bleiben erhalten, danach zeigt die App, was neu ist.

**Entfernen:** Einstellungen → Apps → Installierte Apps → Auto-Klicker → Deinstallieren.

Voraussetzung: Windows 10 oder 11. Die „Edge WebView2 Runtime“ ist bei Windows 11 dabei; falls sie fehlt, sagt das Setup Bescheid.

## Funktionen

Die App hat vier Bereiche in der Seitenleiste:

### 🖱️ Klicker – *was* gedrückt wird
- Taste oder Maustaste **per Klick** auf der Tastatur- und Maus-Ansicht wählen (Deutsch = QWERTZ, Englisch = US-QWERTY)
- **Abfolge** aus mehreren Schritten – über **„+ Schritt hinzufügen“**:
  Warten · Klick an fester Stelle · Doppel-/Dreifachklick · Mausrad · Tastenkombination (z. B. Strg + C) ·
  Text tippen · **Warten auf Farbe** (weiter, sobald an einer Stelle eine bestimmte Farbe erscheint)
- **Aufnehmen wie TinyTask:** Maus, Klicks und Tasten mit Timing aufnehmen, Esc beendet. Abspielen mit
  **Tempo 0,25× bis 10×** und **Wiederholungen**
- **Schritte wiederholen:** einen Teil der Abfolge mehrmals ausführen, dann weiter (z. B. Schritte 2–4 · 10×)
- Schritte anklicken zum Bearbeiten, mit ‹ › verschieben
- **Profile** anlegen, umbenennen, duplizieren und als `.autoklicker`-Datei **mit Freunden teilen**
- **Mini-Modus:** kleines Fenster im Vordergrund mit Profilwahl und Start/Stopp

### ⚙️ Steuerung – *wie und wann*

![Steuerung](docs/screenshot-steuerung.png)

- Drücke pro Sekunde, Durchläufe (oder endlos), Haltedauer
- **Ein/Aus-Taste** frei wählbar (Standard: Num 0), Modus **Umschalten** oder **Halten**
- **Zufälliger Abstand** und **Pixel-Versatz** – wirkt menschlicher
- **Zeitplan:** automatisch stoppen nach X Minuten oder täglich zu einer Uhrzeit starten
- **Nur in diesem Programm** (optional): pausiert, sobald ein anderes Fenster vorne ist. Standard: klickt überall
- Ton und Einblendung oben am Bildschirm beim Ein- und Ausschalten

### 💡 Beleuchtung – echte RGB-Lichter

![Beleuchtung](docs/screenshot-beleuchtung.png)

- Steuert Tastatur, Maus und Lüfter über [OpenRGB](https://openrgb.org/) – **Einrichtung mit einem Klick**
- Effekte: Statisch, Atmen, Welle, Farbwechsel, Verlauf, Funkeln – mit **Live-Vorschau**
- **Eigene Muster pro Taste malen** (z. B. WASD rot)
- **Beim Tippen:** Tasten leuchten auf oder senden einen Wellenring aus
- **Klicker-Modus:** Abfolge-Tasten leuchten, solange der Klicker läuft – bei Esc blitzt alles rot
- Beim Schließen bekommt deine Beleuchtung ihren vorherigen Zustand zurück

### 🎨 Aussehen
- Akzentfarbe wählen, erkannte Tastatur und Maus (Marke und Modell), Deutsch / English
- **Statistik:** gesendete Drücke, Laufzeit und Starts, heute und insgesamt (bleibt auf deinem PC)

### 🛡️ Sicherheit
- **Esc = Not-Aus**, stoppt immer sofort – auch Aufnahmen und das Warten auf eine Farbe
- **Auto-Sperre:** nach 5 Minuten ohne Benutzung reagiert die Ein/Aus-Taste erst wieder, wenn du die App öffnest
- Importierte Profile werden streng geprüft, Updates vor dem Installieren per Prüfsumme (SHA-256)

> ⚠️ Viele Online-Spiele verbieten Auto-Klicker in ihren Regeln. Benutzung auf eigene Verantwortung.

## Selbst bauen

```powershell
python -m pip install pyinstaller pywebview pillow
python install.py              # baut App + Setup-Datei und installiert die App auf diesem PC
python install.py --no-local   # nur bauen
```

| Datei | Inhalt |
|---|---|
| `autoclicker.pyw` | Technik: Tasten drücken, Abfolgen, Aufnahmen, Ein/Aus-Taste, Not-Aus, Profile, Updates, OpenRGB |
| `ui/index.html` | Oberfläche (läuft in Edge WebView2 über pywebview) |
| `setup.py`, `install_core.py` | Setup-Datei und Installation (Verknüpfungen, Deinstallation) |
| `make_icon.py` | zeichnet das App-Icon |

### Neue Version veröffentlichen

1. In `autoclicker.pyw` die Zeile `VERSION = "…"` hochzählen.
2. `python install.py --no-local`
3. `gh release create vX.Y.Z AutoKlicker-Setup-X.Y.Z.exe --title "Auto-Klicker X.Y.Z" --notes-file notes.md`
   (oben Deutsch, nach einer Zeile `---` Englisch – daraus macht die App das Fenster „Was ist neu“)

Alle installierten Apps bieten das Update danach beim nächsten Start an.

---

## English

**Auto Clicker** presses keys and mouse buttons for you – with sequences, TinyTask-style recordings, a schedule,
RGB lighting and an emergency stop.

![Auto Clicker](docs/screenshot-en.png)

**Install:** download `AutoKlicker-Setup-x.y.z.exe` from [Releases](https://github.com/Sayman123/auto-klicker/releases/latest),
double-click, confirm. If Windows SmartScreen warns, click **More info → Run anyway** (the file just isn't code-signed).
The app checks for updates and installs them with one click. Switch the language at the bottom left.

- **Clicker:** pick keys on an on-screen keyboard and mouse (US-QWERTY in English), build sequences with waits,
  fixed-spot clicks, double/triple clicks, mouse wheel, key combos, typed text and **wait for color**;
  **repeat steps** inside a sequence; **record** mouse and keyboard and replay at 0.25×–10× with repeats; profiles you can share as files; mini mode
- **Controls:** speed, runs, hold time, toggle key (toggle or hold), random interval, pixel offset, **schedule**,
  optionally **only in one program** (pauses when another window is in front)
- **Lighting:** control real RGB devices via OpenRGB (one-click setup), effects with live preview,
  **paint per-key patterns**, react to typing, clicker mode
- **Safety:** **Esc always stops**, auto-lock after 5 min idle, updates verified by checksum

> ⚠️ Many online games forbid auto clickers. Use at your own risk.
