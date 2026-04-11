import psycopg2
import psycopg2.extras
import numpy as np
import bcrypt
from datetime import datetime

from config import DATABASE_URL, SUPERADMIN_IIN, SUPERADMIN_NAME, SUPERADMIN_PASSWORD


# ═══════════════════════════════════════════════════════════════
#  Подключение
# ═══════════════════════════════════════════════════════════════

def get_connection():
    """Создать подключение к PostgreSQL."""
    conn = psycopg2.connect(DATABASE_URL)
    return conn


# ═══════════════════════════════════════════════════════════════
#  Инициализация БД
# ═══════════════════════════════════════════════════════════════

def init_db():
    """Создать таблицы, если не существуют."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS organizations (
            id   SERIAL PRIMARY KEY,
            name VARCHAR(255) UNIQUE NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id          SERIAL PRIMARY KEY,
            iin         VARCHAR(12) UNIQUE NOT NULL,
            name        VARCHAR(255) NOT NULL,
            password_hash VARCHAR(255),
            encoding    BYTEA,
            access_level INTEGER NOT NULL DEFAULT 1,
            created_at  TIMESTAMP DEFAULT NOW()
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS logs (
            id          SERIAL PRIMARY KEY,
            user_id     INTEGER REFERENCES users(id) ON DELETE SET NULL,
            iin         VARCHAR(12) NOT NULL,
            name        VARCHAR(255),
            action      VARCHAR(50) NOT NULL,
            timestamp   TIMESTAMP DEFAULT NOW()
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS leads (
            id                SERIAL PRIMARY KEY,
            organization_name VARCHAR(255) NOT NULL,
            email             VARCHAR(255) NOT NULL,
            message           TEXT,
            created_at        TIMESTAMP DEFAULT NOW()
        )
    """)

    conn.commit()
    conn.close()
    print("✅ Таблицы созданы")

def create_superadmin():
    """Создать суперадмина, если его ещё нет."""
    conn = get_connection()
    cursor = conn.cursor()

    password_hash = bcrypt.hashpw(
        SUPERADMIN_PASSWORD.strip().encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")

    cursor.execute("SELECT id FROM users WHERE iin = %s", (SUPERADMIN_IIN,))

    if cursor.fetchone() is None:
        cursor.execute(
            """INSERT INTO users (iin, name, password_hash, encoding, access_level)
               VALUES (%s, %s, %s, NULL, 3)""",
            (SUPERADMIN_IIN, SUPERADMIN_NAME, password_hash)
        )
        print(f"✅ Суперадмин создан: {SUPERADMIN_NAME} (ИИН: {SUPERADMIN_IIN})")
    else:
        cursor.execute(
            "UPDATE users SET password_hash = %s, name = %s WHERE iin = %s",
            (password_hash, SUPERADMIN_NAME, SUPERADMIN_IIN)
        )
        print("ℹ️  Суперадмин обновлён")

    conn.commit()
    conn.close()

# ═══════════════════════════════════════════════════════════════
#  Пользователи
# ═══════════════════════════════════════════════════════════════

def add_user(iin, name, encoding, access_level, password=None):
    """Добавить пользователя (студента / преподавателя)."""
    conn = get_connection()
    cursor = conn.cursor()

    try:
        password_hash = None
        if password:
            password_hash = bcrypt.hashpw(
                password.encode("utf-8"),
                bcrypt.gensalt()
            ).decode("utf-8")

        encoding_bytes = encoding.tobytes() if encoding is not None else None

        cursor.execute(
            """INSERT INTO users (iin, name, password_hash, encoding, access_level)
               VALUES (%s, %s, %s, %s, %s)""",
            (iin, name, password_hash, encoding_bytes, access_level)
        )

        conn.commit()
        return {"status": "USER_ADDED", "message": f"Пользователь {name} добавлен"}

    except psycopg2.IntegrityError:
        conn.rollback()
        return {"status": "USER_EXISTS", "message": "Пользователь с таким ИИН уже существует"}

    except Exception as e:
        conn.rollback()
        return {"status": "ERROR", "message": str(e)}

    finally:
        conn.close()


def get_user_by_iin(iin):
    """Получить пользователя по ИИН."""
    conn = get_connection()
    cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)

    cursor.execute(
        "SELECT id, iin, name, password_hash, encoding, access_level FROM users WHERE iin = %s",
        (iin,)
    )

    row = cursor.fetchone()
    conn.close()

    if row is None:
        return None

    user = dict(row)

    if user["encoding"] is not None:
        user["encoding"] = np.frombuffer(user["encoding"], dtype=np.float64)

    return user


def get_all_users():
    """Получить всех пользователей (без encoding для списков)."""
    conn = get_connection()
    cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)

    cursor.execute(
        "SELECT id, iin, name, access_level, created_at FROM users ORDER BY created_at DESC"
    )

    rows = cursor.fetchall()
    conn.close()

    return [dict(row) for row in rows]


def get_users_by_level(max_level):
    """Получить пользователей с уровнем доступа <= max_level."""
    conn = get_connection()
    cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)

    cursor.execute(
        "SELECT id, iin, name, access_level, created_at FROM users WHERE access_level <= %s ORDER BY created_at DESC",
        (max_level,)
    )

    rows = cursor.fetchall()
    conn.close()

    return [dict(row) for row in rows]


def get_all_users_with_encodings():
    """Получить всех пользователей с encoding (для биометрической проверки)."""
    conn = get_connection()
    cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)

    cursor.execute(
        "SELECT id, iin, name, encoding, access_level FROM users WHERE encoding IS NOT NULL"
    )

    rows = cursor.fetchall()
    conn.close()

    users = []
    for row in rows:
        user = dict(row)
        user["encoding"] = np.frombuffer(user["encoding"], dtype=np.float64)
        users.append(user)

    return users


def delete_user(user_id):
    """Удалить пользователя."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("DELETE FROM users WHERE id = %s", (user_id,))
    deleted = cursor.rowcount

    conn.commit()
    conn.close()

    if deleted > 0:
        return {"status": "DELETED", "message": "Пользователь удалён"}
    return {"status": "NOT_FOUND", "message": "Пользователь не найден"}


# ═══════════════════════════════════════════════════════════════
#  Логи
# ═══════════════════════════════════════════════════════════════

def save_log(iin, name, action):
    """Сохранить лог входа/выхода."""
    conn = get_connection()
    cursor = conn.cursor()

    # найти user_id по iin
    cursor.execute("SELECT id FROM users WHERE iin = %s", (iin,))
    row = cursor.fetchone()
    user_id = row[0] if row else None

    cursor.execute(
        "INSERT INTO logs (user_id, iin, name, action) VALUES (%s, %s, %s, %s)",
        (user_id, iin, name, action)
    )

    conn.commit()
    conn.close()


def get_logs(limit=100):
    """Получить последние логи."""
    conn = get_connection()
    cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)

    cursor.execute(
        "SELECT id, iin, name, action, timestamp FROM logs ORDER BY timestamp DESC LIMIT %s",
        (limit,)
    )

    rows = cursor.fetchall()
    conn.close()

    return [dict(row) for row in rows]


def get_logs_by_iin(iin, limit=50):
    """Получить логи конкретного пользователя."""
    conn = get_connection()
    cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)

    cursor.execute(
        "SELECT id, iin, name, action, timestamp FROM logs WHERE iin = %s ORDER BY timestamp DESC LIMIT %s",
        (iin, limit)
    )

    rows = cursor.fetchall()
    conn.close()

    return [dict(row) for row in rows]


# ═══════════════════════════════════════════════════════════════
#  Заявки (Leads)
# ═══════════════════════════════════════════════════════════════

def save_lead(organization_name, email, message):
    """Сохранить заявку на сотрудничество."""
    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            """INSERT INTO leads (organization_name, email, message)
               VALUES (%s, %s, %s)""",
            (organization_name, email, message)
        )
        conn.commit()
        return {"status": "LEAD_SAVED", "message": "Заявка отправлена"}
    except Exception as e:
        conn.rollback()
        return {"status": "ERROR", "message": str(e)}
    finally:
        conn.close()


def get_leads(limit=50):
    """Получить последние заявки."""
    conn = get_connection()
    cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)

    cursor.execute(
        "SELECT id, organization_name, email, message, created_at FROM leads ORDER BY created_at DESC LIMIT %s",
        (limit,)
    )

    rows = cursor.fetchall()
    conn.close()

    return [dict(row) for row in rows]
