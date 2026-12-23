
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import mysql.connector
from dotenv import load_dotenv

# Đường dẫn đến backend/.env
BASE_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BASE_DIR / ".env")


class DatabaseConfigurationError(Exception):
    """Database environment variables are missing or unsuitable for deployment."""


def get_connection():
    if not os.getenv("MYSQL_PASSWORD"):
        raise DatabaseConfigurationError("MYSQL_PASSWORD is missing")
    if os.getenv("VERCEL"):
        required = ("MYSQL_HOST", "MYSQL_USER", "MYSQL_DATABASE")
        if any(not os.getenv(key) for key in required):
            raise DatabaseConfigurationError("Vercel MySQL configuration is incomplete")
        if os.getenv("MYSQL_HOST", "").lower() in {"localhost", "127.0.0.1", "::1"}:
            raise DatabaseConfigurationError("Vercel cannot reach a local MySQL host")
    options = {}
    if os.getenv("MYSQL_SSL_CA"):
        options.update(ssl_ca=os.environ["MYSQL_SSL_CA"], ssl_verify_cert=True, ssl_verify_identity=True)
    if os.getenv("MYSQL_SSL_CA_PEM"):
        # Cloud deployments can store the provider's CA in an environment variable.
        with NamedTemporaryFile(mode="w", suffix=".pem", encoding="utf-8", delete=False) as ca:
            ca.write(os.environ["MYSQL_SSL_CA_PEM"].replace("\\n", "\n"))
            ca_path = ca.name
        try:
            return connect_with_options(dict(ssl_ca=ca_path, ssl_verify_cert=True, ssl_verify_identity=True))
        finally:
            os.unlink(ca_path)
    return connect_with_options(options)


def connect_with_options(options):
    connection = mysql.connector.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.environ["MYSQL_PASSWORD"],
        database=os.getenv(
            "MYSQL_DATABASE", "clothes_store"
        ),
        connection_timeout=10,
        **options
    )
    try:
        cursor = connection.cursor()
        try:
            cursor.execute("SET time_zone = '+00:00'")
        finally:
            cursor.close()
    except Exception:
        connection.close()
        raise
    return connection
