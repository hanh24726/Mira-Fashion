"""Integration test on a uniquely named, disposable MySQL database. Run as a module."""
import os
import re
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch

from fastapi.testclient import TestClient
from backend.app.database import get_connection
from backend.app.main import app
from .shop_flows import flows
from .business_browser import test_browser

ROOT = Path(__file__).resolve().parents[2]


def execute_script(cur, source):
    for statement in source.split(";"):
        if statement.strip():
            cur.execute(statement)


def test_accounts():
    header = {"X-Store-Request": "1", "Origin": "http://127.0.0.1:5500"}
    with TestClient(app, headers=header) as customer, TestClient(app, headers=header) as admin:
        user = {"email": "customer@example.org", "name": "Khách kiểm thử",
                "password": uuid4().hex, "confirm_password": ""}
        user["confirm_password"] = user["password"]
        login = {k: user[k] for k in ("email", "password")}
        assert customer.get("/api/account").status_code == 401
        assert customer.post("/api/auth/register", json={**user,"role":"admin"}).status_code == 422
        assert customer.post("/api/auth/register", json=user).status_code == 201
        assert customer.post("/api/auth/register", json=user).status_code == 409
        assert customer.post("/api/auth/login", json={**login,"password":"wrong"}).json()["detail"] == "Mật khẩu không chính xác."
        assert customer.post("/api/auth/login", json={"email":"missing@example.org","password":"wrong"}).json()["detail"] == "Tài khoản không tồn tại."
        assert customer.post("/api/auth/login", json=login, headers={"Origin":"https://example.org"}).status_code == 403
        assert customer.post("/api/auth/login", json=login).status_code == 200
        info = customer.get("/api/account").json()
        assert info["role"] == "customer" and "password_hash" not in info
        assert customer.patch("/api/account", json={"name":"Kiểm thử", "phone":"0900000000",
                                                    "gender":"female","age":23,"address":"Quận 1"}).status_code == 200
        profile = customer.get("/api/account").json()
        assert profile["phone"] == "0900000000" and profile["gender"] == "female"
        assert profile["age"] == 23 and profile["address"] == "Quận 1"
        assert customer.get("/api/admin/accounts").status_code == 403
        old_token = customer.cookies.get("n8_session")
        new = uuid4().hex
        assert customer.post("/api/account/password", json={"current_password":login["password"],
                             "password":new, "confirm_password":new}).status_code == 200
        with TestClient(app) as stale:
            stale.cookies.set("n8_session", old_token)
            assert stale.get("/api/account").status_code == 401
        login["password"] = new
        admin_data = {**user, "email":"admin@example.org"}
        assert admin.post("/api/auth/register", json=admin_data).status_code == 201
        with get_connection() as conn, conn.cursor() as cur:
            cur.execute("UPDATE accounts SET role='admin' WHERE email=%s", (admin_data["email"],))
            conn.commit()
        assert admin.post("/api/auth/login", json={"email":admin_data["email"],"password":admin_data["password"]}).status_code == 200
        for locked in [True, False]:
            assert admin.patch(f"/api/admin/accounts/{info['id']}", json={"locked": locked}).status_code == 200
            repeat = admin.patch(f"/api/admin/accounts/{info['id']}", json={"locked": locked})
            assert repeat.status_code == 409
            assert repeat.json()["detail"] == ("Tài khoản không đủ điều kiện khóa." if locked else "Tài khoản không đủ điều kiện mở khóa.")
            assert customer.get("/api/account").status_code == 401
            assert customer.post("/api/auth/login", json=login).status_code == (401 if locked else 200)
        accounts = admin.get("/api/admin/accounts?search=customer").json()
        assert accounts["total"] == 1 and {"email","id","name","phone","locked","created_at"} <= set(accounts["accounts"][0])
        detail = admin.get(f"/api/admin/accounts/{info['id']}").json()
        assert detail["email"] == login["email"] and detail["phone"] == "0900000000"
        assert detail["gender"] == "female" and detail["age"] == 23 and detail["address"] == "Quận 1"
        assert admin.get("/api/admin/accounts?search=0900000000").json()["total"] == 1
        assert customer.post("/api/auth/logout").status_code == 200
        assert customer.get("/api/account").status_code == 401
        for _ in range(5):
            assert customer.post("/api/auth/login", json={**login,"password":"wrong"}).status_code == 401
        assert customer.post("/api/auth/login", json=login).status_code == 429
        with get_connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM account_status_history")
            assert cur.fetchone()[0] == 2
            cur.execute("SELECT COUNT(*) FROM product_variants")
            assert cur.fetchone()[0] == 0


def run():
    name = "clothes_test_" + uuid4().hex
    if not re.fullmatch(r"clothes_test_[0-9a-f]{32}", name):
        raise ValueError("Unsafe test database name")
    with get_connection() as control, control.cursor() as cur:
        cur.execute(f"CREATE DATABASE `{name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        try:
            with patch.dict(os.environ, {"MYSQL_DATABASE":name}):
                with get_connection() as conn, conn.cursor() as setup:
                    setup.execute("SELECT DATABASE()")
                    assert setup.fetchone()[0] == name
                    schema = (ROOT / "database/schema.sql").read_text(encoding="utf-8")
                    execute_script(setup, schema.split("USE clothes_store;",1)[1])
                    execute_script(setup, (ROOT / "database/migrations/001_business.sql").read_text(encoding="utf-8"))
                    execute_script(setup, (ROOT / "database/migrations/002_customer_profiles.sql").read_text(encoding="utf-8"))
                    execute_script(setup, (ROOT / "database/migrations/003_promotion_claims.sql").read_text(encoding="utf-8"))
                    execute_script(setup, (ROOT / "database/migrations/004_order_item_reviews.sql").read_text(encoding="utf-8"))
                test_accounts()
                test_browser(*flows())
        finally:
            cur.execute(f"DROP DATABASE `{name}`")
    print("Isolated MySQL: accounts, cart, checkout, promotions, COD, cancellation, reviews and all six admin use cases OK.")


if __name__ == "__main__":
    run()
