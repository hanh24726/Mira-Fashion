"""Back up and apply missing checkout migrations to the configured MySQL database."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
from datetime import datetime, timezone
from uuid import uuid4

from backend.app.database import get_connection

ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS = [
    ("004_order_item_reviews.sql", "reviews", {"order_item_id"}),
    ("005_order_note.sql", "orders", {"customer_note"}),
    ("006_order_cancellation.sql", "orders", {"cancelled_at", "cancellation_reason"}),
    ("007_vnpay.sql", "payments", {"vnpay_ref", "vnpay_transaction_no", "vnpay_created_at"}),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--mysqldump", default=shutil.which("mysqldump"))
    args = parser.parse_args()
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT DATABASE()")
        database = cur.fetchone()[0]
        pending = []
        for filename, table, expected in MIGRATIONS:
            cur.execute(f"SHOW COLUMNS FROM `{table}`")
            columns = {row[0] for row in cur.fetchall()}
            if expected <= columns:
                continue
            if expected & columns:
                raise SystemExit(f"Migration {filename} đã chạy một phần. Cần kiểm tra thủ công.")
            pending.append(filename)
        print("Database:", database, "Migrations còn thiếu:", pending)
        if not args.apply or not pending:
            return
        if not args.mysqldump:
            raise SystemExit("Cần đường dẫn mysqldump qua --mysqldump.")
        backup_dir = ROOT / "backups"
        backup_dir.mkdir(exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup = backup_dir / f"pre-checkout-{stamp}-{uuid4().hex}.sql"
        env = os.environ.copy()
        env["MYSQL_PWD"] = os.environ["MYSQL_PASSWORD"]
        command = [args.mysqldump, "--no-defaults", "--protocol=TCP", "--single-transaction",
                   "--no-tablespaces", "--default-character-set=utf8mb4",
                   "--host", os.getenv("MYSQL_HOST", "127.0.0.1"),
                   "--port", os.getenv("MYSQL_PORT", "3306"),
                   "--user", os.getenv("MYSQL_USER", "root"), database]
        with backup.open("xb") as output:
            subprocess.run(command, stdout=output, env=env, check=True)
        if backup.stat().st_size == 0:
            raise SystemExit("Sao lưu rỗng. Đã dừng trước migration.")
        print("Đã sao lưu:", backup)
        for filename in pending:
            sql = (ROOT / "database" / "migrations" / filename).read_text(encoding="utf-8")
            sql = "\n".join(line for line in sql.splitlines() if not line.strip().startswith("--"))
            for statement in sql.split(";"):
                if statement.strip():
                    cur.execute(statement)
            conn.commit()
            print("Đã áp dụng", filename)


if __name__ == "__main__":
    main()
