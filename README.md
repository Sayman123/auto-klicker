<p align="center">
  <img src="ui/logo.png" width="96" alt="Auto-Klicker">
</p>

<h1 align="center">Auto-Klicker</h1>

<p align="center">
  Drückt automatisch Tasten und Maustasten – schnell, einstellbar und mit Not-Aus.<br>
  <a href="https://github.com/Sayman123/auto-klicker/releases/latest"><b>⬇ Neueste Version herunterladen</b></a>
  &nbsp;·&nbsp; <a href="#english">English</a>
</p>

![Auto-Klicker](docs/screenshot.png)

## Installieren

1. Unter [**Releases**](https://github.com/Sayman123/auto-klicker/releases/latest) die Datei `AutoKlicker-Setup-x.y.z.exe` herunterladen.
2. Doppelklick → **Ja** → fertig. Die App liegt danach auf dem Desktop und im Startmenü.
3. Windows zeigt evtl. *„Der Computer wurde durch Windows geschützt“* – das liegt nur daran, dass die Datei nicht
   kostenpflichtig signiert ist. Auf **Weitere Informationen → Trotzdem ausführen** klicken.

**Updates:** Die App prüft beim Start, ob es eine neue Version gibt (oder jederzeit über **„Nach Updates suchen“**
unten links), und zeigt dann den Knopf **„Jetzt aktualisieren“**. Ein Klick genügt, deine Einstellungen bleiben erhalten.

**Entfernen:** Einstellungen → Apps → Installierte Apps → Auto-Klicker → Deinstallieren.

Voraussetzung: Windows 10 oder 11 (die „Edge WebView2 Runtime“ ist bei Windows 11 dabei; falls sie fehlt, sagt das Setup Bescheid).

## Funktionen

- **Taste wählen per Klick** auf eine Tastatur- und Maus-Ansicht – oder eine **Abfolge** mehrerer Tasten
- **Aufnehmen wie TinyTask:** Maus, Klicks und Tasten mit Timing aufnehmen und abspielen (Esc beendet die Aufnahme)
- Abfolge mit **Wartezeiten**, **Klicks an festen Stellen**, **Doppel-/Dreifachklick**, **Mausrad**, **Tastenkombis**
  (z. B. Strg + C), **Text tippen** und **Warten auf Farbe** (weiter, sobald an einer Stelle eine Farbe erscheint)
- Aufnahmen mit **Abspiel-Tempo** (0,25× bis 10×) und **Wiederholungen**
- **Zeitplan:** automatisch stoppen nach X Minuten oder täglich zu einer Uhrzeit starten; **Pixel-Versatz** für Klicks
- **Profile teilen:** als `.autoklicker`-Datei exportieren und beim Freund importieren
- **Mini-Modus:** kleines Fenster im Vordergrund mit Profilwahl und Start/Stopp
- **Aussehen-Tab:** Akzentfarbe wählen, erkannte Tastatur/Maus (Marke und Modell) anzeigen
- **Beleuchtung** echter Tastaturen, Mäuse und Lüfter über [OpenRGB](https://openrgb.org/) (Einrichtung mit einem Klick):
  flüssige Effekte (Welle, Atmen, Verlauf, Funkeln …), **eigene Muster pro Taste malen**, Reaktion beim Tippen
  (Aufleuchten, Wellenring) und **Klicker-Modus** (Abfolge-Tasten leuchten, Esc blitzt rot) – mit Live-Vorschau
- Tastatur-Ansicht passend zur Sprache: Deutsch = QWERTZ, Englisch = US-QWERTY
- **Ein/Aus-Taste** frei wählbar (Standard: Num 0), Modus **Umschalten** oder **Halten**
- **Esc = Not-Aus**, stoppt immer sofort
- **Auto-Sperre:** nach 5 Minuten ohne Benutzung reagiert die Ein/Aus-Taste erst wieder, wenn man die App öffnet
- Tempo, Wiederholungen, Haltedauer, **zufälliger Abstand**, **feste Mausposition**
- **Profile** (anlegen, umbenennen, duplizieren, löschen)
- **Einblendung** oben am Bildschirm, Ton beim Ein/Aus
- **Deutsch / English**

> ⚠️ Viele Online-Spiele verbieten Auto-Klicker in ihren Regeln. Benutzung auf eigene Verantwortung.

## Selbst bauen

```powershell
python -m pip install pyinstaller pywebview pillow
python install.py              # baut App + Setup-Datei und installiert die App auf diesem PC
python install.py --no-local   # nur bauen
```

| Datei | Inhalt |
|---|---|
| `autoclicker.pyw` | Technik: Tasten drücken, Ein/Aus-Taste, Not-Aus, Sperre, Profile, Updates |
| `ui/index.html` | Oberfläche (läuft in Edge WebView2 über pywebview) |
| `setup.py`, `install_core.py` | Setup-Datei und Installation (Verknüpfungen, Deinstallation) |
| `make_icon.py` | zeichnet das App-Icon |

### Neue Version veröffentlichen

1. In `autoclicker.pyw` die Zeile `VERSION = "…"` hochzählen.
2. `python install.py --no-local`
3. `gh release create vX.Y.Z AutoKlicker-Setup-X.Y.Z.exe --title "Auto-Klicker X.Y.Z" --notes "Was ist neu …"`

Alle installierten Apps bieten das Update danach beim nächsten Start an.

---

## English

**Auto Clicker** presses keys and mouse buttons for you – fast, configurable, with an emergency stop.

![Auto Clicker](docs/screenshot-en.png)

**Install:** download `AutoKlicker-Setup-x.y.z.exe` from [Releases](https://github.com/Sayman123/auto-klicker/releases/latest),
double-click, confirm. If Windows SmartScreen warns, click **More info → Run anyway** (the file just isn't code-signed).
The app checks for updates on start and offers a one-click **Update now**. Switch the language at the bottom left.

Features: click-to-pick keys or key sequences, **TinyTask-style recording** of mouse and keyboard, waits and fixed click
positions in sequences, **share profiles** as `.autoklicker` files, **mini mode**, accent colors, device detection,
**RGB lighting via OpenRGB**, US-QWERTY layout in English, custom toggle key (default Num 0, toggle or hold), **Esc emergency stop**,
auto-lock after 5 min idle, speed / repetitions / hold time, random interval, fixed mouse position, profiles, on-screen overlay.

> ⚠️ Many online games forbid auto clickers. Use at your own risk.
