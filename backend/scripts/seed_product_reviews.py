"""Add the two requested store-authored reviews to each catalog product.

Run with --apply. Existing customer reviews and orders are left untouched.
The two locked accounts make these seeded reviews identifiable and unusable for login.
"""
import argparse
import secrets

from backend.app.database import get_connection
from backend.app.services.accounts import password_hash


REVIEWS = (
    ("mira-review-5@example.invalid", "Mira Fashion", 5, "áo đẹp"),
    ("mira-review-4@example.invalid", "Mira Fashion", 4, "Đồ phù hợp"),
)


def run(apply: bool) -> None:
    conn = get_connection()
    try:
        with conn.cursor(dictionary=True) as cur:
            cur.execute("SELECT DATABASE() AS name")
            if cur.fetchone()["name"] != "clothes_store":
                raise RuntimeError("Chỉ được chạy trên database clothes_store.")
            cur.execute("SELECT COUNT(*) AS total FROM products")
            products = cur.fetchone()["total"]
            print(f"Products: {products}; maximum new reviews: {products * len(REVIEWS)}")
            if not apply:
                print("Dry run only. Use --apply to insert reviews.")
                return
            inserted = 0
            for email, name, rating, comment in REVIEWS:
                cur.execute("SELECT id,name,role,locked FROM accounts WHERE email=%s FOR UPDATE", (email,))
                user = cur.fetchone()
                if user:
                    if (user["name"], user["role"], user["locked"]) != (name, "customer", 1):
                        raise RuntimeError("Email dữ liệu mẫu đang được tài khoản khác sử dụng.")
                    user_id = user["id"]
                else:
                    cur.execute(
                        "INSERT INTO accounts(email,name,password_hash,role,locked) "
                        "VALUES(%s,%s,%s,'customer',1)",
                        (email, name, password_hash(secrets.token_urlsafe(32))),
                    )
                    user_id = cur.lastrowid
                cur.execute(
                    "INSERT INTO reviews(user_id,product_id,rating,comment) "
                    "SELECT %s,p.id,%s,%s FROM products p "
                    "WHERE NOT EXISTS (SELECT 1 FROM reviews r "
                    "WHERE r.user_id=%s AND r.product_id=p.id)",
                    (user_id, rating, comment, user_id),
                )
                inserted += cur.rowcount
            conn.commit()
            print(f"Inserted {inserted} reviews; rerunning will not duplicate them.")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Ghi hai đánh giá cho mỗi sản phẩm")
    run(parser.parse_args().apply)
