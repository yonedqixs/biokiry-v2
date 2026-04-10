from datetime import timedelta
from functools import wraps
import csv
import io
import re
import secrets
import smtplib
import threading
import time
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from urllib.parse import quote
from pathlib import Path

import bcrypt
import numpy as np
from flask import (
    Flask, jsonify, render_template, request, session,
    send_from_directory, redirect, make_response,
)
from flask_cors import CORS
from PIL import Image, ImageOps
from werkzeug.exceptions import RequestEntityTooLarge

from config import (
    SECRET_KEY,
    SESSION_LIFETIME_HOURS,
    SESSION_COOKIE_SECURE,
    FACE_DISTANCE_THRESHOLD,
    PORT,
    DEBUG,
    DESKTOP_AUTH_TTL_SECONDS,
    BIOKIRY_EXE_URL,
    SMTP_HOST,
    SMTP_PORT,
    SMTP_USER,
    SMTP_PASSWORD,
    SMTP_FROM,
    LEADS_EMAIL_TO,
)
from database import (
    init_db,
    create_superadmin,
    add_user,
    get_user_by_iin,
    get_all_users,
    get_users_by_level,
    get_all_users_with_encodings,
    delete_user,
    save_log,
    get_logs,
    get_logs_by_iin,
    save_lead,
)

app = Flask(__name__)
app.secret_key = SECRET_KEY
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=SESSION_LIFETIME_HOURS)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = SESSION_COOKIE_SECURE
app.config["MAX_CONTENT_LENGTH"] = 6 * 1024 * 1024

CORS(app, supports_credentials=True)

_startup_done = False
_desktop_auth_sessions = {}
_desktop_auth_lock = threading.Lock()


def _local_exe_path():
    return Path(app.static_folder) / "downloads" / "BioKiry.exe"


def _download_url_for_site():
    if BIOKIRY_EXE_URL:
        return BIOKIRY_EXE_URL
    return "/download/BioKiry.exe"


def _exe_available_for_download():
    if BIOKIRY_EXE_URL:
        return True
    return _local_exe_path().exists()


def bootstrap_app():
    """Initialize DB and ensure superadmin exists."""
    global _startup_done
    if _startup_done:
        return

    init_db()
    create_superadmin()
    _startup_done = True


bootstrap_app()


def _build_session_user(user):
    return {
        "user_id": int(user["id"]),
        "iin": str(user["iin"]),
        "name": str(user["name"]),
        "access_level": int(user["access_level"]),
    }


def _start_payload_session(payload):
    session.clear()
    session.permanent = True
    session["user"] = {
        "user_id": int(payload["user_id"]),
        "iin": str(payload["iin"]),
        "name": str(payload["name"]),
        "access_level": int(payload["access_level"]),
    }


def _start_user_session(user):
    _start_payload_session(_build_session_user(user))


def _get_session_user():
    data_user = session.get("user")
    if not isinstance(data_user, dict):
        return None

    required_fields = {"user_id", "iin", "name", "access_level"}
    if not required_fields.issubset(data_user.keys()):
        return None

    return data_user


def _extract_face_encoding_from_upload(photo):
    """Decode upload safely and extract one face encoding with bounded memory usage."""
    try:
        import face_recognition
    except Exception as exc:
        return None, f"Server cannot process face recognition now: {exc}"

    try:
        if hasattr(photo.stream, "seek"):
            photo.stream.seek(0)

        image_pil = Image.open(photo.stream)
        image_pil = ImageOps.exif_transpose(image_pil).convert("RGB")

        resample = Image.Resampling.LANCZOS if hasattr(Image, "Resampling") else Image.LANCZOS
        image_pil.thumbnail((1280, 1280), resample)

        image = np.asarray(image_pil)
        face_locations = face_recognition.face_locations(image, model="hog")
        encodings = face_recognition.face_encodings(
            image,
            known_face_locations=face_locations,
            num_jitters=1,
            model="small",
        )
    except Exception as exc:
        return None, f"Photo processing error: {exc}"

    if not encodings:
        return None, "No face found in photo"

    return np.array(encodings[0], dtype=np.float64), None


def _verify_user_face(user, input_encoding):
    if user.get("encoding") is None:
        return False, "Biometric data is not registered for this user"

    distance = float(np.linalg.norm(user["encoding"] - input_encoding))
    if distance < FACE_DISTANCE_THRESHOLD:
        return True, None

    return False, "Biometric check failed"


def _is_valid_iin(iin):
    return re.fullmatch(r"\d{12}", str(iin).strip()) is not None


def _purge_desktop_sessions():
    now = time.time()
    with _desktop_auth_lock:
        expired_codes = []
        for code, state in _desktop_auth_sessions.items():
            created_at = float(state.get("created_at", 0.0))
            if now - created_at > DESKTOP_AUTH_TTL_SECONDS:
                expired_codes.append(code)

        for code in expired_codes:
            _desktop_auth_sessions.pop(code, None)


def _desktop_session_state(code):
    _purge_desktop_sessions()
    with _desktop_auth_lock:
        state = _desktop_auth_sessions.get(code)
        if state is None:
            return None
        return dict(state)


def _desktop_set_state(code, **kwargs):
    with _desktop_auth_lock:
        state = _desktop_auth_sessions.get(code)
        if state is None:
            return None
        state.update(kwargs)
        return dict(state)


def _send_lead_email(org_name, email, message):
    """Send email notification about new lead (non-blocking)."""
    if not all([SMTP_HOST, SMTP_USER, SMTP_PASSWORD, LEADS_EMAIL_TO]):
        return

    def _send():
        try:
            msg = MIMEMultipart()
            msg["From"] = SMTP_FROM or SMTP_USER
            msg["To"] = LEADS_EMAIL_TO
            msg["Subject"] = f"BioKiry — Новая заявка от {org_name}"

            body = f"""Новая заявка на сотрудничество:

Организация: {org_name}
Email: {email}
Сообщение:
{message}

---
BioKiry System
"""
            msg.attach(MIMEText(body, "plain", "utf-8"))

            with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
                server.starttls()
                server.login(SMTP_USER, SMTP_PASSWORD)
                server.send_message(msg)
        except Exception as exc:
            print(f"⚠️ Email send failed: {exc}")

    threading.Thread(target=_send, daemon=True).start()


@app.errorhandler(RequestEntityTooLarge)
def handle_file_too_large(_error):
    return jsonify({"status": "ERROR", "message": "Photo is too large. Max size is 6 MB."}), 413


def session_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        data_user = _get_session_user()
        if data_user is None:
            return jsonify({"status": "ERROR", "message": "Authentication required"}), 401

        request.user = data_user
        return f(*args, **kwargs)

    return decorated


def role_required(min_level):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            data_user = _get_session_user()
            if data_user is None:
                return jsonify({"status": "ERROR", "message": "Authentication required"}), 401

            if int(data_user.get("access_level", 0)) < min_level:
                return jsonify({"status": "ACCESS_DENIED", "message": "Insufficient permissions"}), 403

            request.user = data_user
            return f(*args, **kwargs)

        return decorated

    return decorator


# ═══════════════════════════════════════════════════════════════
#  Pages
# ═══════════════════════════════════════════════════════════════

@app.route("/", methods=["GET"])
def landing_page():
    return render_template("landing.html")


@app.route("/clients/kstu", methods=["GET"])
def kstu_panel():
    return render_template(
        "kstu.html",
        exe_download_url=_download_url_for_site(),
        exe_available=_exe_available_for_download(),
    )


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "OK", "service": "BioKiry API", "version": "4.0"})


# ═══════════════════════════════════════════════════════════════
#  Auth
# ═══════════════════════════════════════════════════════════════

@app.route("/auth/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}

    iin = str(data.get("iin", "")).strip()
    password = data.get("password")
    encoding = data.get("encoding")

    if not _is_valid_iin(iin):
        return jsonify({"status": "ERROR", "message": "IIN must contain 12 digits"}), 400

    user = get_user_by_iin(iin)
    if user is None:
        return jsonify({"status": "DENIED", "message": "User not found"}), 404

    if int(user["access_level"]) == 3:
        if not password:
            return jsonify({"status": "ERROR", "message": "Password is required"}), 400

        pwd_hash = user.get("password_hash")
        if not pwd_hash or not bcrypt.checkpw(str(password).encode("utf-8"), pwd_hash.encode("utf-8")):
            return jsonify({"status": "DENIED", "message": "Invalid password"}), 401

        _start_user_session(user)
        save_log(user["iin"], user["name"], "ВХОД")

        payload = _build_session_user(user)
        return jsonify({"status": "SUCCESS", **payload})

    if encoding is None:
        return jsonify({"status": "ERROR", "message": "Biometric verification is required"}), 400

    try:
        input_encoding = np.array(encoding, dtype=np.float64)
    except Exception:
        return jsonify({"status": "ERROR", "message": "Invalid face encoding format"}), 400

    is_ok, reason = _verify_user_face(user, input_encoding)
    if not is_ok:
        return jsonify({"status": "DENIED", "message": reason}), 401

    _start_user_session(user)
    save_log(user["iin"], user["name"], "ВХОД")

    payload = _build_session_user(user)
    return jsonify({"status": "SUCCESS", **payload})


@app.route("/auth/desktop/start", methods=["POST"])
def desktop_auth_start():
    data = request.get_json(silent=True) or {}
    iin = str(data.get("iin", "")).strip()

    if not _is_valid_iin(iin):
        return jsonify({"status": "ERROR", "message": "IIN must contain 12 digits"}), 400

    user = get_user_by_iin(iin)
    if user is None:
        return jsonify({"status": "DENIED", "message": "User not found"}), 404

    if int(user["access_level"]) < 2:
        return jsonify({"status": "ACCESS_DENIED", "message": "Insufficient permissions"}), 403

    if int(user["access_level"]) == 3:
        return jsonify({"status": "DENIED", "message": "Superadmin must use static password login"}), 400

    code = secrets.token_urlsafe(24)
    base_url = request.host_url.rstrip("/")
    launch_url = f"biokiry://auth?code={quote(code)}&iin={quote(iin)}&server={quote(base_url, safe=':/')}"

    _purge_desktop_sessions()
    with _desktop_auth_lock:
        _desktop_auth_sessions[code] = {
            "status": "PENDING",
            "message": "Awaiting BioKiry.exe confirmation",
            "iin": iin,
            "created_at": time.time(),
            "payload": None,
            "used": False,
        }

    return jsonify(
        {
            "status": "PENDING",
            "code": code,
            "launch_url": launch_url,
            "expires_in": DESKTOP_AUTH_TTL_SECONDS,
        }
    )


@app.route("/auth/desktop/complete", methods=["POST"])
def desktop_auth_complete():
    data = request.get_json(silent=True) or {}

    code = str(data.get("code", "")).strip()
    iin = str(data.get("iin", "")).strip()
    encoding = data.get("encoding")

    if not code or not _is_valid_iin(iin):
        return jsonify({"status": "ERROR", "message": "Invalid code or IIN"}), 400

    state = _desktop_session_state(code)
    if state is None:
        return jsonify({"status": "ERROR", "message": "Desktop auth session not found or expired"}), 404

    if state.get("status") != "PENDING":
        return jsonify({"status": state.get("status", "ERROR"), "message": state.get("message", "Already processed")}), 400

    if state.get("iin") != iin:
        _desktop_set_state(code, status="DENIED", message="IIN mismatch")
        return jsonify({"status": "DENIED", "message": "IIN mismatch"}), 403

    if encoding is None:
        return jsonify({"status": "ERROR", "message": "Biometric encoding is required"}), 400

    user = get_user_by_iin(iin)
    if user is None:
        _desktop_set_state(code, status="DENIED", message="User not found")
        return jsonify({"status": "DENIED", "message": "User not found"}), 404

    if int(user["access_level"]) < 2:
        _desktop_set_state(code, status="DENIED", message="Insufficient permissions")
        return jsonify({"status": "ACCESS_DENIED", "message": "Insufficient permissions"}), 403

    if int(user["access_level"]) == 3:
        _desktop_set_state(code, status="DENIED", message="Superadmin must use password")
        return jsonify({"status": "DENIED", "message": "Superadmin must use password"}), 400

    try:
        input_encoding = np.array(encoding, dtype=np.float64)
    except Exception:
        return jsonify({"status": "DENIED", "message": "Invalid face encoding format"}), 400

    is_ok, reason = _verify_user_face(user, input_encoding)
    if not is_ok:
        return jsonify({"status": "DENIED", "message": f"{reason}. Try again..."}), 401

    payload = _build_session_user(user)
    _desktop_set_state(code, status="APPROVED", message="Desktop biometric verification successful", payload=payload)

    return jsonify({"status": "APPROVED", "message": "Desktop biometric verification successful"})


@app.route("/auth/desktop/status/<code>", methods=["GET"])
def desktop_auth_status(code):
    state = _desktop_session_state(code)
    if state is None:
        return jsonify({"status": "EXPIRED", "message": "Desktop auth session expired"}), 404

    return jsonify({"status": state.get("status", "ERROR"), "message": state.get("message", "")})


@app.route("/auth/desktop/finalize", methods=["POST"])
def desktop_auth_finalize():
    data = request.get_json(silent=True) or {}
    code = str(data.get("code", "")).strip()

    if not code:
        return jsonify({"status": "ERROR", "message": "Code is required"}), 400

    state = _desktop_session_state(code)
    if state is None:
        return jsonify({"status": "EXPIRED", "message": "Desktop auth session expired"}), 404

    if state.get("status") != "APPROVED":
        return jsonify({"status": state.get("status", "ERROR"), "message": state.get("message", "Desktop auth is not approved")}), 400

    if state.get("used"):
        return jsonify({"status": "ERROR", "message": "Code already used"}), 400

    payload = state.get("payload") or {}
    if not payload:
        return jsonify({"status": "ERROR", "message": "Approved payload is missing"}), 500

    _start_payload_session(payload)
    save_log(payload["iin"], payload["name"], "ВХОД")
    _desktop_set_state(code, used=True)

    return jsonify({"status": "SUCCESS", **payload})


@app.route("/auth/logout", methods=["POST"])
@session_required
def logout():
    data_user = request.user
    save_log(data_user["iin"], data_user["name"], "ВЫХОД")
    session.clear()
    return jsonify({"status": "SUCCESS", "message": "Logged out"})


@app.route("/auth/me", methods=["GET"])
@session_required
def me():
    data_user = request.user
    return jsonify({"status": "SUCCESS", **data_user})


# ═══════════════════════════════════════════════════════════════
#  Face check
# ═══════════════════════════════════════════════════════════════

@app.route("/check_face", methods=["POST"])
def check_face():
    data = request.get_json(silent=True) or {}

    try:
        encoding = np.array(data["encoding"], dtype=np.float64)
        users = get_all_users_with_encodings()

        if not users:
            return jsonify({"status": "DENIED", "message": "Database is empty"})

        min_distance = float("inf")
        best_user = None

        for user in users:
            dist = float(np.linalg.norm(user["encoding"] - encoding))
            if dist < min_distance:
                min_distance = dist
                best_user = user

        if min_distance < FACE_DISTANCE_THRESHOLD:
            return jsonify(
                {
                    "status": "SUCCESS",
                    "name": best_user["name"],
                    "iin": best_user["iin"],
                    "access_level": best_user["access_level"],
                }
            )

        return jsonify({"status": "DENIED", "message": "Face not recognized"})

    except Exception as exc:
        return jsonify({"status": "ERROR", "message": str(exc)}), 500


# ═══════════════════════════════════════════════════════════════
#  Users
# ═══════════════════════════════════════════════════════════════

@app.route("/users", methods=["GET"])
@role_required(min_level=2)
def list_users():
    data_user = request.user
    level = int(data_user["access_level"])

    if level >= 3:
        users = get_all_users()
    else:
        users = get_users_by_level(1)

    for user in users:
        if user.get("created_at"):
            user["created_at"] = user["created_at"].isoformat()

    return jsonify({"status": "SUCCESS", "users": users})


@app.route("/users/add", methods=["POST"])
@role_required(min_level=2)
def add_user_route():
    data = request.get_json(silent=True) or {}
    data_user = request.user

    iin = str(data.get("iin", "")).strip()
    name = str(data.get("name", "")).strip()
    encoding = data.get("encoding")
    password = data.get("password")

    try:
        access_level = int(data.get("access_level", 1))
    except Exception:
        return jsonify({"status": "ERROR", "message": "Invalid access level"}), 400

    if not _is_valid_iin(iin):
        return jsonify({"status": "ERROR", "message": "IIN must contain 12 digits"}), 400

    if not name:
        return jsonify({"status": "ERROR", "message": "Full name is required"}), 400

    if access_level not in (1, 2):
        return jsonify({"status": "ERROR", "message": "Access level can only be 1 or 2"}), 400

    if int(data_user["access_level"]) == 2 and access_level >= 2:
        return jsonify({"status": "ACCESS_DENIED", "message": "Teacher can add students only"}), 403

    encoding_array = np.array(encoding, dtype=np.float64) if encoding is not None else None
    result = add_user(iin, name, encoding_array, access_level, password)
    return jsonify(result)


@app.route("/users/add-photo", methods=["POST"])
@role_required(min_level=2)
def add_user_by_photo_route():
    data_user = request.user
    photo = request.files.get("photo")

    if photo is None or not photo.filename:
        return jsonify({"status": "ERROR", "message": "Photo is not uploaded"}), 400

    filename = photo.filename.strip()
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in {"jpg", "jpeg", "png"}:
        return jsonify({"status": "ERROR", "message": "Only JPG/JPEG/PNG are allowed"}), 400

    base_name = filename.rsplit(".", 1)[0]
    match = re.match(r"^(\d{12})_(.+)$", base_name)
    if not match:
        return jsonify({"status": "ERROR", "message": "Filename must be in format IIN_FIO"}), 400

    iin = match.group(1)
    name = match.group(2).replace("_", " ").strip()
    if not name:
        return jsonify({"status": "ERROR", "message": "Cannot parse full name from filename"}), 400

    try:
        access_level = int(request.form.get("access_level", "1"))
    except Exception:
        return jsonify({"status": "ERROR", "message": "Invalid access level"}), 400

    if access_level not in (1, 2):
        return jsonify({"status": "ERROR", "message": "Access level can only be 1 or 2"}), 400

    if int(data_user["access_level"]) == 2 and access_level >= 2:
        return jsonify({"status": "ACCESS_DENIED", "message": "Teacher can add students only"}), 403

    password = request.form.get("password")

    encoding_array, error_message = _extract_face_encoding_from_upload(photo)
    if encoding_array is None:
        return jsonify({"status": "ERROR", "message": error_message}), 400

    result = add_user(iin, name, encoding_array, access_level, password)
    return jsonify(result)


@app.route("/users/<int:user_id>", methods=["DELETE"])
@role_required(min_level=3)
def delete_user_route(user_id):
    data_user = request.user
    if int(data_user["user_id"]) == int(user_id):
        return jsonify({"status": "ACCESS_DENIED", "message": "Cannot delete current superadmin"}), 400

    result = delete_user(user_id)
    return jsonify(result)


# ═══════════════════════════════════════════════════════════════
#  Logs
# ═══════════════════════════════════════════════════════════════

@app.route("/logs", methods=["GET"])
@session_required
def list_logs():
    data_user = request.user
    level = int(data_user["access_level"])

    if level >= 2:
        logs_data = get_logs(limit=200)
    else:
        logs_data = get_logs_by_iin(data_user["iin"], limit=50)

    for log in logs_data:
        if log.get("timestamp"):
            log["timestamp"] = log["timestamp"].isoformat()

    return jsonify({"status": "SUCCESS", "logs": logs_data})


@app.route("/log", methods=["POST"])
@session_required
def log_action():
    data = request.get_json(silent=True) or {}
    data_user = request.user

    action = str(data.get("action", "ВХОД"))
    save_log(data_user["iin"], data_user["name"], action)

    return jsonify({"status": "LOG_SAVED"})


@app.route("/logs/export", methods=["GET"])
@role_required(min_level=2)
def export_logs_csv():
    """Export logs as CSV file."""
    data_user = request.user
    level = int(data_user["access_level"])

    if level >= 2:
        logs_data = get_logs(limit=5000)
    else:
        logs_data = get_logs_by_iin(data_user["iin"], limit=500)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "ИИН", "ФИО", "Действие", "Время"])

    for log in logs_data:
        ts = log.get("timestamp", "")
        if hasattr(ts, "isoformat"):
            ts = ts.strftime("%Y-%m-%d %H:%M:%S")
        writer.writerow([
            log.get("id", ""),
            log.get("iin", ""),
            log.get("name", ""),
            log.get("action", ""),
            ts,
        ])

    response = make_response(output.getvalue())
    response.headers["Content-Type"] = "text/csv; charset=utf-8"
    response.headers["Content-Disposition"] = "attachment; filename=biokiry_logs.csv"
    return response


# ═══════════════════════════════════════════════════════════════
#  Leads
# ═══════════════════════════════════════════════════════════════

@app.route("/leads", methods=["POST"])
def submit_lead():
    """Accept partnership request from landing page."""
    data = request.get_json(silent=True) or {}

    org_name = str(data.get("organization", "")).strip()
    email = str(data.get("email", "")).strip()
    message = str(data.get("message", "")).strip()

    if not org_name:
        return jsonify({"status": "ERROR", "message": "Укажите название организации"}), 400

    if not email or "@" not in email:
        return jsonify({"status": "ERROR", "message": "Укажите корректный email"}), 400

    if not message:
        return jsonify({"status": "ERROR", "message": "Напишите сообщение"}), 400

    result = save_lead(org_name, email, message)

    if result.get("status") == "LEAD_SAVED":
        _send_lead_email(org_name, email, message)

    return jsonify(result)


# ═══════════════════════════════════════════════════════════════
#  Downloads
# ═══════════════════════════════════════════════════════════════

@app.route("/download/BioKiry.exe", methods=["GET"])
def download_biokiry_exe():
    local_exe = _local_exe_path()
    if local_exe.exists():
        return send_from_directory(str(local_exe.parent), local_exe.name, as_attachment=True, max_age=0)

    if BIOKIRY_EXE_URL:
        return redirect(BIOKIRY_EXE_URL)

    return jsonify({
        "status": "ERROR",
        "message": "BioKiry.exe is not published yet."
    }), 404


if __name__ == "__main__":
    bootstrap_app()
    app.run(host="0.0.0.0", port=PORT, debug=DEBUG)
