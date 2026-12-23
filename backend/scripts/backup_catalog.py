"""Create and verify a pre-migration backup. Restores only in a new scratch database."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
from uuid import uuid4

from backend.app.database import get_connection

ROOT = Path(__file__).resolve().parents[2]


def binary(name, directory):
    path = directory / (name + ".exe") if directory else shutil.which(name)
    if not path or not Path(path).is_file():
        raise FileNotFoundError(f"Không tìm thấy {name}. Có thể chỉ định --mysql-bin.")
    return str(path)


def signature(cur, schema, table):
    # Only call with verified/generated database names and fixed table names.
    cur.execute(f"SELECT * FROM `{schema}`.`{table}` ORDER BY id")
    h = hashlib.sha256()
    count = 0
    for row in cur:
        h.update(repr(row).encode("utf-8"))
        h.update(b"\n")
        count += 1
    return count, h.digest()


def main(directory):
    env = os.environ.copy()
    env["MYSQL_PWD"] = env["MYSQL_PASSWORD"]
    connection = ["--no-defaults", "--protocol=TCP", "--host", env.get("MYSQL_HOST", "127.0.0.1"),
                  "--port", env.get("MYSQL_PORT", "3306"), "--user", env.get("MYSQL_USER", "root"),
                  "--default-character-set=utf8mb4"]
    dump = binary("mysqldump", directory)
    mysql = binary("mysql", directory)
    backup_dir = ROOT / "backups"
    backup_dir.mkdir(exist_ok=True)
    target = backup_dir / ("pre-001-" + uuid4().hex + ".sql")
    temp = target.with_suffix(".partial")
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT DATABASE()")
        if cur.fetchone()[0] != "clothes_store":
            raise ValueError("Cấu hình không trỏ đến clothes_store.")
        cur.execute("SHOW FULL TABLES")
        if {row[0] for row in cur.fetchall()} != {"products", "categories"}:
            raise ValueError("Schema đã thay đổi. Cần rà soát lại phạm vi sao lưu.")
        try:
            with temp.open("xb") as out:
                subprocess.run([dump,*connection,"--single-transaction","--no-tablespaces",
                                "--set-gtid-purged=OFF","clothes_store"], env=env, stdout=out, check=True)
            scratch = "clothes_verify_" + uuid4().hex
            cur.execute(f"CREATE DATABASE `{scratch}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
            try:
                with temp.open("rb") as source:
                    subprocess.run([mysql,*connection,scratch], env=env, stdin=source, check=True)
                for table in ("categories", "products"):
                    original = signature(cur, "clothes_store", table)
                    if signature(cur, scratch, table) != original:
                        raise ValueError("Bản phục hồi khác dữ liệu nguồn.")
                    print(table, original[0], "rows verified")
            finally:
                cur.execute(f"DROP DATABASE `{scratch}`")
            temp.replace(target)
            print("Verified backup:", target)
        finally:
            temp.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mysql-bin", type=Path)
    main(parser.parse_args().mysql_bin)
