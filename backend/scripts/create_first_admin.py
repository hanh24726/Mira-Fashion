"""Interactive first administrator provisioning for the local database operator."""
from getpass import getpass
from fastapi import HTTPException
from mysql.connector import IntegrityError
from pydantic import ValidationError
from backend.app.routers.auth import Registration, confirm
from backend.app.services.accounts import password_hash, transaction


def main():
    try:
        data = Registration(email=input("Email quản trị: "), name=input("Họ tên: "),
                            password=getpass("Mật khẩu (ít nhất 10 ký tự): "),
                            confirm_password=getpass("Nhập lại mật khẩu: "))
        confirm(data)
    except (ValidationError, HTTPException):
        raise SystemExit("Thông tin hoặc xác nhận mật khẩu chưa hợp lệ.") from None
    try:
        with transaction() as cur:
            cur.execute("SELECT GET_LOCK('n8_first_admin',10) AS locked")
            if cur.fetchone()["locked"] != 1:
                raise SystemExit("Một tiến trình khác đang khởi tạo tài khoản.")
            cur.execute("SELECT id FROM accounts WHERE role='admin' LIMIT 1")
            if cur.fetchone():
                raise SystemExit("Database đã có quản trị viên.")
            cur.execute("INSERT INTO accounts(email,name,password_hash,role) VALUES(%s,%s,%s,'admin')",
                        (str(data.email).lower(),data.name.strip(),password_hash(data.password)))
    except IntegrityError:
        raise SystemExit("Email đã được sử dụng. Dùng địa chỉ riêng cho quản trị viên.") from None
    print("Đã tạo quản trị viên đầu tiên.")


if __name__ == "__main__":
    main()
