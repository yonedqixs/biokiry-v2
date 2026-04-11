import os
from dotenv import load_dotenv

load_dotenv()

# Database
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://localhost:5432/kstubiokiry")
if DATABASE_URL.startswith("postgres") and "onrender.com" in DATABASE_URL and "sslmode=" not in DATABASE_URL:
    joiner = "&" if "?" in DATABASE_URL else "?"
    DATABASE_URL = f"{DATABASE_URL}{joiner}sslmode=require"

# Session / app security
SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-production-very-secret-key")
SESSION_LIFETIME_HOURS = int(os.getenv("SESSION_LIFETIME_HOURS", "24"))
SESSION_COOKIE_SECURE = os.getenv(
    "SESSION_COOKIE_SECURE",
    "false" if os.getenv("DEBUG", "False").lower() == "true" else "true",
).lower() == "true"

# Desktop auth
DESKTOP_AUTH_TTL_SECONDS = int(os.getenv("DESKTOP_AUTH_TTL_SECONDS", "180"))

# Download URL for BioKiry.exe (optional external link, e.g. GitHub Release)
BIOKIRY_EXE_URL = os.getenv("BIOKIRY_EXE_URL", "").strip()

# Superadmin
SUPERADMIN_IIN = os.getenv("SUPERADMIN_IIN", "000000000000")
SUPERADMIN_NAME = os.getenv("SUPERADMIN_NAME", "Суперадмин")
SUPERADMIN_PASSWORD = os.getenv("SUPERADMIN_PASSWORD", "admin123").strip()

# Biometrics
FACE_DISTANCE_THRESHOLD = float(os.getenv("FACE_DISTANCE_THRESHOLD", "0.6"))

# Server
PORT = int(os.getenv("PORT", "5000"))
DEBUG = os.getenv("DEBUG", "False").lower() == "true"

# SMTP (email для заявок)
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", "")
LEADS_EMAIL_TO = os.getenv("LEADS_EMAIL_TO", "")
