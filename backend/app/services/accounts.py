import hashlib
import hmac
import os
import secrets
from contextlib import contextmanager

from fastapi import HTTPException
from ..database import get_connection

COOKIE = "n8_session"
PROFILE = "u.id,u.email,u.name,u.phone,u.role,u.locked,pr.gender,pr.age,pr.address"


@contextmanager
def transaction():
    conn = get_connection()
    try:
        with conn.cursor(dictionary=True) as cursor:
            yield cursor
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=32768, r=8, p=1, maxmem=64 << 20)
    return salt + "." + digest.hex()


DUMMY_HASH = password_hash(secrets.token_urlsafe(32))


def matches(password, stored):
    return hmac.compare_digest(stored, password_hash(password, stored.split(".")[0]))


def digest(token):
    return hashlib.sha256(token.encode()).digest()


def identity(cursor, request, admin=False, lock=False):
    token = request.cookies.get(COOKIE)
    if not token:
        raise HTTPException(401, "Vui lòng đăng nhập.")
    cursor.execute("SELECT " + PROFILE + " FROM accounts u JOIN sessions s ON s.user_id=u.id "
                   "LEFT JOIN user_profiles pr ON pr.user_id=u.id "
                   "WHERE s.token_hash=%s AND s.expires_at>UTC_TIMESTAMP() AND u.locked=0" +
                   (" FOR UPDATE" if lock else ""), (digest(token),))
    user = cursor.fetchone()
    if not user:
        raise HTTPException(401, "Phiên đăng nhập đã hết hạn.")
    if admin and user["role"] != "admin":
        raise HTTPException(403, "Chức năng dành cho quản trị viên.")
    return user


def set_session(cursor, request, response, user_id):
    token = secrets.token_urlsafe(32)
    cursor.execute("INSERT INTO sessions(token_hash,user_id,expires_at) "
                   "VALUES(%s,%s,UTC_TIMESTAMP()+INTERVAL 12 HOUR)", (digest(token), user_id))
    response.set_cookie(COOKIE, token, max_age=43200, httponly=True, samesite="strict",
                        secure=bool(os.getenv("VERCEL")) or request.url.scheme == "https", path="/api")
