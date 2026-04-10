"""Register biokiry:// protocol to current executable (Windows, HKCU)."""

import sys


def ensure_protocol_registered():
    """
    Register protocol handler for biokiry:// to current EXE.
    Works only for frozen Windows build (BioKiry.exe).
    """
    if sys.platform != "win32":
        return False

    if not getattr(sys, "frozen", False):
        # Do not register protocol to python.exe in dev mode.
        return False

    try:
        import winreg
    except Exception:
        return False

    exe_path = str(sys.executable)
    base = r"Software\Classes\biokiry"

    try:
        key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, base)
        winreg.SetValueEx(key, "", 0, winreg.REG_SZ, "URL:BioKiry Protocol")
        winreg.SetValueEx(key, "URL Protocol", 0, winreg.REG_SZ, "")
        key.Close()

        icon = winreg.CreateKey(winreg.HKEY_CURRENT_USER, base + r"\DefaultIcon")
        winreg.SetValueEx(icon, "", 0, winreg.REG_SZ, f"\"{exe_path}\",0")
        icon.Close()

        cmd = winreg.CreateKey(winreg.HKEY_CURRENT_USER, base + r"\shell\open\command")
        winreg.SetValueEx(cmd, "", 0, winreg.REG_SZ, f"\"{exe_path}\" \"%1\"")
        cmd.Close()
        return True
    except Exception:
        return False

