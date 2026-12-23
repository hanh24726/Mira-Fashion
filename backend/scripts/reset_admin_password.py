"""Reset an existing administrator password from the local database host."""

from getpass import getpass

from pydantic import EmailStr, TypeAdapter, ValidationError

from backend.app.services.accounts import password_hash, transaction


def main():
    try:
        email = str(TypeAdapter(EmailStr).validate_python(input("Email quản trị cần đặt lại: ").strip())).lower()
    except ValidationError:
        raise SystemExit("Email chưa hợp lệ.") from None

    password = getpass("Mật khẩu mới (10-128 ký tự): ")
    confirmation = getpass("Nhập lại mật khẩu mới: ")
    if not 10 <= len(password) <= 128 or password != confirmation:
        raise SystemExit("Mật khẩu chưa hợp lệ hoặc không khớp.")

    with transaction() as cur:
        cur.execute("SELECT id,locked FROM accounts WHERE email=%s AND role='admin' FOR UPDATE", (email,))
        admin = cur.fetchone()
        if not admin:
            raise SystemExit("Không tìm thấy tài khoản quản trị với email này.")
        cur.execute("UPDATE accounts SET password_hash=%s WHERE id=%s", (password_hash(password), admin["id"]))
        cur.execute("DELETE FROM sessions WHERE user_id=%s", (admin["id"],))
        cur.execute("DELETE FROM login_limits WHERE email=%s", (email,))

    print("Đã đặt lại mật khẩu và đăng xuất các phiên cũ.")
    if admin["locked"]:
        print("Tài khoản vẫn đang bị khóa; cần quản trị viên khác mở khóa trước khi đăng nhập.")


if __name__ == "__main__":
    main()
