"""Apply the additive voucher-claim table to the local clothes_store database."""
from pathlib import Path

from backend.app.database import get_connection

ROOT = Path(__file__).resolve().parents[2]


def main():
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT DATABASE()")
        if cur.fetchone()[0] != "clothes_store":
            raise RuntimeError("Migration này chỉ áp dụng cho clothes_store.")
        cur.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema=DATABASE() "
                    "AND table_name='promotion_claims'")
        if cur.fetchone()[0]:
            print("promotion_claims already exists; migration not repeated.")
            return
        cur.execute((ROOT / "database/migrations/003_promotion_claims.sql").read_text(encoding="utf-8").strip())
        cur.execute("SHOW COLUMNS FROM promotion_claims")
        columns = {row[0] for row in cur.fetchall()}
        if not {"id", "promotion_id", "user_id", "used_order_id", "claimed_at"} <= columns:
            raise RuntimeError("Bảng promotion_claims không đúng cấu trúc mong đợi.")
        print("Applied migration 003: promotion_claims.")


if __name__ == "__main__":
    main()
