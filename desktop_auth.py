"""Desktop protocol handler for web authorization via BioKiry.exe."""

import time
from urllib.parse import parse_qs, unquote, urlparse
import tkinter as tk
from tkinter import messagebox

import requests

from client_config import SERVER_URL
from gui import App


TRANSIENT_HTTP_CODES = {502, 503, 504, 520, 521, 522, 524}
RETRY_DELAYS = [1.0, 1.5, 2.0, 3.0, 4.0]


def _show_message(kind, title, text):
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)

    if kind == "info":
        messagebox.showinfo(title, text)
    elif kind == "warning":
        messagebox.showwarning(title, text)
    else:
        messagebox.showerror(title, text)

    root.destroy()


def _parse_protocol_url(protocol_url):
    parsed = urlparse(protocol_url)
    if parsed.scheme.lower() != "biokiry":
        return None, "Неверный протокол запуска"

    target = (parsed.netloc or parsed.path.strip("/")).lower()
    if target != "auth":
        return None, "Неверный тип команды в ссылке"

    query = parse_qs(parsed.query)
    code = (query.get("code", [""])[0] or "").strip()
    iin = (query.get("iin", [""])[0] or "").strip()
    server = (query.get("server", [SERVER_URL])[0] or SERVER_URL).strip()

    if not code:
        return None, "В ссылке отсутствует code"

    if not iin.isdigit() or len(iin) != 12:
        return None, "В ссылке отсутствует корректный ИИН"

    server = unquote(server).rstrip("/")
    return {"code": code, "iin": iin, "server": server}, None


def _desktop_complete_request(data, encoding):
    payload = {
        "code": data["code"],
        "iin": data["iin"],
        "encoding": encoding.tolist(),
    }

    url = f"{data['server']}/auth/desktop/complete"

    for attempt, delay in enumerate(RETRY_DELAYS, start=1):
        try:
            response = requests.post(url, json=payload, timeout=25)
        except Exception as exc:
            if attempt < len(RETRY_DELAYS):
                time.sleep(delay)
                continue
            return {
                "status": "DENIED",
                "message": f"Ошибка соединения с сервером: {exc}",
            }

        # Render free can return transient 503/502 while waking up.
        if response.status_code in TRANSIENT_HTTP_CODES:
            if attempt < len(RETRY_DELAYS):
                time.sleep(delay)
                continue
            return {
                "status": "DENIED",
                "message": f"Сервер временно недоступен (HTTP {response.status_code}). Повторите вход через 10-20 сек.",
            }

        try:
            body = response.json()
        except Exception:
            preview = (response.text or "").strip().replace("\n", " ")[:200]
            return {
                "status": "DENIED",
                "message": f"Сервер вернул не-JSON ответ (HTTP {response.status_code}). {preview}",
            }

        if response.ok and body.get("status") == "APPROVED":
            return {
                "status": "SUCCESS",
                "name": "Биометрия подтверждена",
                "iin": data["iin"],
                "access_level": 2,
            }

        return {
            "status": "DENIED",
            "message": body.get("message", f"Авторизация отклонена (HTTP {response.status_code})"),
        }

    return {
        "status": "DENIED",
        "message": "Сервер временно недоступен. Повторите вход.",
    }


def run_desktop_auth(protocol_url):
    """Run biometric verification for a protocol launch like biokiry://auth?..."""
    data, error = _parse_protocol_url(protocol_url)
    if error:
        _show_message("error", "BioKiry", error)
        return 1

    _show_message(
        "info",
        "BioKiry",
        "Откроется интерфейс BioKiry. Нажмите 'Запустить камеру' и посмотрите в объектив.",
    )

    checker = lambda encoding: _desktop_complete_request(data, encoding)

    app = App(
        checker=checker,
        auto_start=True,
        close_on_success=True,
        window_title="BioKiry - Авторизация",
        header_title="BioKiry",
        subtitle="Авторизация через BioKiry.exe",
    )
    app.run()

    if app.auth_success:
        _show_message(
            "info",
            "BioKiry",
            "Биометрия подтверждена. Вернитесь в браузер, вход завершится автоматически.",
        )
        return 0

    return 1
