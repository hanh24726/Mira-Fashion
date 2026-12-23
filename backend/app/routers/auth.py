import re
from typing import Literal
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from mysql.connector import IntegrityError
from ..services.accounts import (COOKIE, DUMMY_HASH, digest, identity, matches, password_hash,
                                 set_session, transaction)

router = APIRouter(prefix="/api", tags=["Accounts"])


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Credentials(Payload):
    email: EmailStr = Field(max_length=254)
    password: str = Field(min_length=1, max_length=128)


class Registration(Credentials):
    name: str = Field(min_length=1, max_length=120, pattern=r"\S")
    password: str = Field(min_length=10, max_length=128)
    confirm_password: str = Field(max_length=128)


class Contact(Payload):
    name: str = Field(min_length=1, max_length=120, pattern=r"\S")
    phone: str = Field(max_length=25)

    @field_validator("phone")
    @classmethod
    def phone_number(cls, value):
        if value and not re.fullmatch(r"\+?[0-9][0-9 ()-]{6,20}[0-9]", value.strip()):
            raise ValueError("Số điện thoại chưa hợp lệ.")
        return value.strip()


class ProfileUpdate(Contact):
    gender: Literal["", "female", "male", "other"] = ""
    age: int | None = Field(default=None, ge=1, le=120)
    address: str = Field(default="", max_length=500)


class ChangePassword(Payload):
    current_password: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=10, max_length=128)
    confirm_password: str = Field(max_length=128)


def confirm(data):
    if data.password != data.confirm_password:
        raise HTTPException(422, "Mật khẩu xác nhận chưa khớp.")


@router.post("/auth/register", status_code=201)
def register(data: Registration):
    confirm(data)
    try:
        with transaction() as cur:
            cur.execute("INSERT INTO accounts(email,name,password_hash) VALUES(%s,%s,%s)",
                        (str(data.email).lower(), data.name.strip(), password_hash(data.password)))
    except IntegrityError as exc:
        if exc.errno == 1062:
            raise HTTPException(409, "Email đã được sử dụng.") from None
        raise
    return {"message": "Đã đăng ký. Vui lòng đăng nhập."}


@router.post("/auth/login")
def login(data: Credentials, request: Request, response: Response):
    email = str(data.email).lower()
    with transaction() as cur:
        cur.execute("INSERT INTO login_limits VALUES(%s,0,UTC_TIMESTAMP()) "
                    "ON DUPLICATE KEY UPDATE email=VALUES(email)", (email,))
        cur.execute("UPDATE login_limits SET failures=0,window_start=UTC_TIMESTAMP() WHERE email=%s "
                    "AND window_start <= UTC_TIMESTAMP()-INTERVAL 15 MINUTE", (email,))
        cur.execute("SELECT failures FROM login_limits WHERE email=%s FOR UPDATE", (email,))
        if cur.fetchone()["failures"] >= 5:
            raise HTTPException(429, "Vui lòng thử đăng nhập lại sau 15 phút.")
        cur.execute("SELECT id,password_hash,locked FROM accounts WHERE email=%s FOR UPDATE", (email,))
        user = cur.fetchone()
        valid = matches(data.password, user["password_hash"] if user else DUMMY_HASH)
        if valid and user and not user["locked"]:
            cur.execute("DELETE FROM login_limits WHERE email=%s", (email,))
            set_session(cur, request, response, user["id"])
            return {"message": "Đã đăng nhập."}
        cur.execute("UPDATE login_limits SET failures=failures+1 WHERE email=%s", (email,))
    if not user:
        raise HTTPException(401, "Tài khoản không tồn tại.")
    if user["locked"]:
        raise HTTPException(401, "Tài khoản đã bị khóa.")
    raise HTTPException(401, "Mật khẩu không chính xác.")


@router.post("/auth/logout")
def logout(request: Request, response: Response):
    with transaction() as cur:
        cur.execute("DELETE FROM sessions WHERE token_hash=%s", (digest(request.cookies.get(COOKIE, "")),))
    response.delete_cookie(COOKIE, path="/api")
    return {"message": "Đã đăng xuất."}


@router.get("/account")
def account(request: Request):
    with transaction() as cur:
        return identity(cur, request)


@router.patch("/account")
def update_account(data: ProfileUpdate, request: Request):
    with transaction() as cur:
        user = identity(cur, request, lock=True)
        cur.execute("UPDATE accounts SET name=%s,phone=%s WHERE id=%s", (data.name.strip(), data.phone, user["id"]))
        cur.execute("INSERT INTO user_profiles(user_id,gender,age,address) VALUES(%s,%s,%s,%s) "
                    "ON DUPLICATE KEY UPDATE gender=VALUES(gender),age=VALUES(age),address=VALUES(address)",
                    (user["id"], data.gender, data.age, data.address.strip()))
    return {"message": "Đã cập nhật tài khoản."}


@router.post("/account/password")
def change_password(data: ChangePassword, request: Request, response: Response):
    confirm(data)
    with transaction() as cur:
        user = identity(cur, request, lock=True)
        cur.execute("SELECT password_hash FROM accounts WHERE id=%s", (user["id"],))
        if not matches(data.current_password, cur.fetchone()["password_hash"]):
            raise HTTPException(403, "Mật khẩu hiện tại chưa đúng.")
        cur.execute("UPDATE accounts SET password_hash=%s WHERE id=%s", (password_hash(data.password), user["id"]))
        cur.execute("DELETE FROM sessions WHERE user_id=%s", (user["id"],))
        set_session(cur, request, response, user["id"])
    return {"message": "Đã đổi mật khẩu."}
