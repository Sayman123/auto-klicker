"""Installiert einen fertigen App-Ordner: nach %LOCALAPPDATA%\\AutoKlicker kopieren, Verknüpfungen, Deinstallation.
Wird von install.py (dein PC) und setup.py (Setup-Datei für andere) benutzt."""
import ctypes
import os
import shutil
import subprocess
import winreg

DEST = os.path.join(os.environ["LOCALAPPDATA"], "AutoKlicker")
EXE = os.path.join(DEST, "AutoKlicker.exe")
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\AutoKlicker"
GERMAN = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x07
NAME = "Auto-Klicker" if GERMAN else "Auto Clicker"
NO_WINDOW = 0x08000000  # keine schwarzen Konsolenfenster aufblitzen lassen


def ps_quote(s):
    return "'" + s.replace("'", "''") + "'"


def install(app_dir, version):
    """app_dir = Ordner mit AutoKlicker.exe, _internal und icon.ico. Einstellungen (settings.json) bleiben erhalten."""
    subprocess.run(["taskkill", "/im", "AutoKlicker.exe", "/f"], capture_output=True, creationflags=NO_WINDOW)
    os.makedirs(DEST, exist_ok=True)
    shutil.rmtree(os.path.join(DEST, "_internal"), ignore_errors=True)
    shutil.copytree(app_dir, DEST, dirs_exist_ok=True)
    if os.path.exists(os.path.join(DEST, "autoclicker.pyw")):  # Rest der allerersten Version
        os.remove(os.path.join(DEST, "autoclicker.pyw"))
    assert os.path.exists(EXE), "AutoKlicker.exe fehlt"

    # Verknüpfungen auf dem Desktop und im Startmenü (alte Namen in beiden Sprachen entfernen)
    ps = f"""
$sh = New-Object -ComObject WScript.Shell
foreach ($dir in [Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs')) {{
  Remove-Item "$dir\\Auto-Klicker.lnk", "$dir\\Auto Clicker.lnk" -ErrorAction SilentlyContinue
  $s = $sh.CreateShortcut("$dir\\{NAME}.lnk")
  $s.TargetPath = {ps_quote(EXE)}; $s.WorkingDirectory = {ps_quote(DEST)}; $s.IconLocation = {ps_quote(EXE + ",0")}
  $s.Save()
  "$dir\\{NAME}.lnk"
}}"""
    links = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, check=True,
                           creationflags=NO_WINDOW).stdout.strip().splitlines()

    # Deinstallation + Eintrag in 'Apps & Features'
    with open(os.path.join(DEST, "uninstall.cmd"), "w", encoding="utf-8") as f:
        f.write("@echo off\nchcp 65001 >nul\ntaskkill /im AutoKlicker.exe /f >nul 2>&1\n"
                + "".join(f'del "{link}" >nul 2>&1\n' for link in links)
                + f'reg delete "HKCU\\{UNINSTALL_KEY}" /f >nul 2>&1\n'
                + f'cd /d "%TEMP%" & rmdir /s /q "{DEST}" & exit\n')
    size_kb = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(DEST) for f in fs) // 1024
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as k:
        for name, value in {"DisplayName": NAME, "DisplayVersion": version, "Publisher": NAME,
                            "DisplayIcon": EXE, "InstallLocation": DEST, "UninstallString": f'"{DEST}\\uninstall.cmd"',
                            "NoModify": 1, "NoRepair": 1, "EstimatedSize": size_kb}.items():
            winreg.SetValueEx(k, name, 0, winreg.REG_DWORD if isinstance(value, int) else winreg.REG_SZ, value)
    subprocess.run(["ie4uinit.exe", "-show"], capture_output=True, creationflags=NO_WINDOW)  # Icon-Cache auffrischen
    return links


def has_webview2():
    """Edge WebView2 Runtime (bei Windows 11 dabei, bei Windows 10 meist über Edge)."""
    guid = r"{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
    for root, path in ((winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{guid}"),
                       (winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{guid}"),
                       (winreg.HKEY_CURRENT_USER, rf"Software\Microsoft\EdgeUpdate\Clients\{guid}")):
        try:
            with winreg.OpenKey(root, path) as k:
                if winreg.QueryValueEx(k, "pv")[0] not in ("", "0.0.0.0"):
                    return True
        except OSError:
            pass
    return False
