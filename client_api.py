"""
Client API wrapper for server interaction.
Auth now uses server-side session cookies (no JWT token in headers).
"""

import requests

from client_config import SERVER_URL, clear_session, set_session

SESSION = requests.Session()


def _safe_json(response):
    try:
        return response.json()
    except Exception:
        preview = (response.text or "").strip().replace("\n", " ")[:200]
        return {
            "status": "ERROR",
            "message": f"Server returned non-JSON response (HTTP {response.status_code}). {preview}",
        }


def login_biometric(iin, encoding):
    """Login with IIN + biometric encoding for student/teacher."""
    try:
        response = SESSION.post(
            f"{SERVER_URL}/auth/login",
            json={"iin": iin, "encoding": encoding.tolist()},
            timeout=15,
        )
        data = _safe_json(response)
        if response.ok and data.get("status") == "SUCCESS":
            set_session(data)
        return data
    except Exception as exc:
        return {"status": "ERROR", "message": f"Connection error: {exc}"}


def login_password(iin, password):
    """Login with IIN + static password (superadmin)."""
    try:
        response = SESSION.post(
            f"{SERVER_URL}/auth/login",
            json={"iin": iin, "password": password},
            timeout=15,
        )
        data = _safe_json(response)
        if response.ok and data.get("status") == "SUCCESS":
            set_session(data)
        return data
    except Exception as exc:
        return {"status": "ERROR", "message": f"Connection error: {exc}"}


def logout():
    """Logout current user and clear local session snapshot."""
    try:
        response = SESSION.post(f"{SERVER_URL}/auth/logout", timeout=10)
        data = _safe_json(response)
        clear_session()
        return data
    except Exception as exc:
        return {"status": "ERROR", "message": str(exc)}


def get_me():
    """Get current user info from session cookie."""
    try:
        response = SESSION.get(f"{SERVER_URL}/auth/me", timeout=10)
        data = _safe_json(response)
        if response.ok and data.get("status") == "SUCCESS":
            set_session(data)
        return data
    except Exception as exc:
        return {"status": "ERROR", "message": str(exc)}


def check_face(encoding):
    """Face check without auth (monitoring mode)."""
    try:
        response = SESSION.post(
            f"{SERVER_URL}/check_face",
            json={"encoding": encoding.tolist()},
            timeout=15,
        )
        return _safe_json(response)
    except Exception as exc:
        return {"status": "ERROR", "message": str(exc)}


def get_users():
    """Get users list (requires teacher/superadmin session)."""
    try:
        response = SESSION.get(f"{SERVER_URL}/users", timeout=10)
        return _safe_json(response)
    except Exception as exc:
        return {"status": "ERROR", "message": str(exc)}


def add_user(iin, name, encoding, access_level, password=None):
    """Add user via JSON payload with encoding."""
    try:
        payload = {
            "iin": iin,
            "name": name,
            "encoding": encoding.tolist() if encoding is not None else None,
            "access_level": access_level,
        }
        if password:
            payload["password"] = password

        response = SESSION.post(f"{SERVER_URL}/users/add", json=payload, timeout=15)
        return _safe_json(response)
    except Exception as exc:
        return {"status": "ERROR", "message": str(exc)}


def delete_user(user_id):
    """Delete user (superadmin only)."""
    try:
        response = SESSION.delete(f"{SERVER_URL}/users/{user_id}", timeout=10)
        return _safe_json(response)
    except Exception as exc:
        return {"status": "ERROR", "message": str(exc)}


def get_logs():
    """Get logs according to current session role."""
    try:
        response = SESSION.get(f"{SERVER_URL}/logs", timeout=10)
        return _safe_json(response)
    except Exception as exc:
        return {"status": "ERROR", "message": str(exc)}


def send_log(action="ВХОД"):
    """Save log action for current session user."""
    try:
        response = SESSION.post(f"{SERVER_URL}/log", json={"action": action}, timeout=10)
        return _safe_json(response)
    except Exception as exc:
        return {"status": "ERROR", "message": str(exc)}

