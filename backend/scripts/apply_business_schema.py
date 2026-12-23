"""Apply 001 after approval. Compare current catalog against the supplied verified backup."""
import argparse
import os
from pathlib import Path
import re
import subprocess
from uuid import uuid4
from .backup_catalog import ROOT, binary, signature
from backend.app.database import get_connection


def apply(backup, mysql_bin):
    if backup.resolve().parent != (ROOT / "backups").resolve() or not backup.is_file():
        raise ValueError("Cần bản sao lưu đã kiểm tra trong backups/.")
    ddl = (ROOT / "database/migrations/001_business.sql").read_text(encoding="utf-8")
    expected = set(re.findall(r"CREATE TABLE (\w+)", ddl))
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT DATABASE(), GET_LOCK('clothes_store_schema_001',5)")
        if cur.fetchone() != ("clothes_store",1):
            raise RuntimeError("Sai database hoặc migration đang chạy.")
        cur.execute("SHOW TABLES")
        current = {r[0] for r in cur.fetchall()}
        if current != {"categories","products"}:
            raise RuntimeError("Schema khác baseline hoặc đã áp dụng. Cần đối chiếu trước khi tiếp tục.")
        scratch = "clothes_verify_" + uuid4().hex
        cur.execute(f"CREATE DATABASE `{scratch}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        try:
            env = os.environ.copy()
            env["MYSQL_PWD"] = env["MYSQL_PASSWORD"]
            with backup.open("rb") as source:
                subprocess.run([binary("mysql",mysql_bin),"--no-defaults","--protocol=TCP","--default-character-set=utf8mb4",
                                "--host",env.get("MYSQL_HOST","127.0.0.1"),"--port",env.get("MYSQL_PORT","3306"),
                                "--user",env.get("MYSQL_USER","root"),scratch],stdin=source,env=env,check=True)
            baseline = {table: signature(cur,scratch,table) for table in current}
            if any(signature(cur,"clothes_store",table)!=value for table,value in baseline.items()):
                raise RuntimeError("Catalog đã đổi sau sao lưu. Tạo bản sao lưu mới.")
            for statement in ddl.split(";"):
                if statement.strip():
                    cur.execute(statement)
            cur.execute("SHOW TABLES")
            if {r[0] for r in cur.fetchall()} != current | expected:
                raise RuntimeError("Danh mục bảng sau migration khác thiết kế.")
            for table,value in baseline.items():
                if signature(cur,"clothes_store",table) != value:
                    raise RuntimeError(f"Dữ liệu bảng {table} đã thay đổi. Giữ bản sao lưu để đối chiếu.")
                print(table,value[0],"rows unchanged")
            cur.execute("SELECT COUNT(*) FROM product_variants")
            print("New tables:",len(expected),"Stock rows:",cur.fetchone()[0])
        finally:
            cur.execute(f"DROP DATABASE `{scratch}`")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--backup",type=Path,required=True)
    parser.add_argument("--mysql-bin",type=Path)
    args=parser.parse_args()
    apply(args.backup,args.mysql_bin)
