
from pathlib import Path
import os
import logging
from urllib.parse import urlsplit
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.responses import JSONResponse
from mysql.connector import Error as DatabaseError
from .database import DatabaseConfigurationError, get_connection
from fastapi.middleware.cors import CORSMiddleware

from .routers.products import router as products_router
from .routers.categories import router as categories_router
from .routers.auth import router as auth_router
from .routers.accounts_admin import router as accounts_router
from .routers.shop import router as shop_router
from .routers.management import router as management_router
from .routers.vnpay import router as vnpay_router

app = FastAPI(
    title="Clothes Store API",
    version="1.0.0"
)

ORIGINS = ["http://localhost:5500", "http://127.0.0.1:5500"]


@app.middleware("http")
async def protect_writes(request: Request, call_next):
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        origin = request.headers.get("origin")
        # A reverse proxy may terminate HTTPS before forwarding to ASGI.
        # Compare the browser origin with the actual request host.
        parsed = urlsplit(origin) if origin else None
        same_host = bool(parsed and parsed.scheme in {"http", "https"}
                         and parsed.netloc.lower() == request.headers.get("host", "").lower()
                         and (not os.getenv("VERCEL") or parsed.scheme == "https"))
        if (origin and origin not in ORIGINS and not same_host) or request.headers.get("X-Store-Request") != "1":
            return JSONResponse({"detail": "Yêu cầu chưa được xác minh."}, status_code=403)
    result = await call_next(request)
    if request.url.path.startswith(("/api/account", "/api/admin", "/api/auth", "/api/orders", "/api/cart")):
        result.headers["Cache-Control"] = "no-store"
    if request.method == "GET" and result.status_code == 200 and request.url.path in {
        "/api/categories", "/api/products", "/api/products/filters"
    }:
        result.headers["Vercel-CDN-Cache-Control"] = "public, s-maxage=15"
    return result


@app.exception_handler(DatabaseError)
async def database_error(request, exc):
    logging.getLogger("uvicorn.error").error("Database request failed: path=%s errno=%s type=%s",
                                            request.url.path, exc.errno, type(exc).__name__)
    return JSONResponse({"detail": "Dịch vụ dữ liệu tạm thời chưa sẵn sàng."}, status_code=503)


@app.exception_handler(DatabaseConfigurationError)
async def database_configuration_error(request, exc):
    logging.getLogger("uvicorn.error").error("Database configuration error: %s", exc)
    return JSONResponse({"detail": "Máy chủ chưa được cấu hình kết nối dữ liệu."}, status_code=503)


@app.get("/api/health", include_in_schema=False)
def health():
    connection = get_connection()
    try:
        with connection.cursor(dictionary=True) as cursor:
            cursor.execute("SELECT TABLE_NAME AS name FROM information_schema.TABLES "
                           "WHERE TABLE_SCHEMA=DATABASE()")
            tables = {row["name"] for row in cursor.fetchall()}
        required = {"products", "categories", "sessions", "carts", "cart_items", "orders",
                    "product_variants", "user_profiles", "reviews", "order_items", "payments",
                    "order_status_history", "account_status_history", "promotions", "promotion_claims",
                    "product_sales_status", "login_limits"}
        if not required.issubset(tables) or not ({"users", "accounts"} & tables):
            return JSONResponse({"status": "unavailable", "detail": "Cơ sở dữ liệu thiếu bảng."},
                                status_code=503, headers={"Cache-Control": "no-store"})
        return JSONResponse({"status": "ok", "database": "connected"},
                            headers={"Cache-Control": "no-store"})
    finally:
        connection.close()


@app.exception_handler(RequestValidationError)
async def invalid_input(request, exc):
    # Account requests may include passwords. Never reflect submitted values.
    if request.method not in {"GET", "HEAD"}:
        return JSONResponse({"detail": "Thông tin nhập chưa hợp lệ."}, status_code=422)
    return await request_validation_exception_handler(request, exc)


app.add_middleware(
    CORSMiddleware,
    allow_origins=ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "X-Store-Request"],
)

app.include_router(products_router)
app.include_router(categories_router)
app.include_router(auth_router)
app.include_router(accounts_router)
app.include_router(shop_router)
app.include_router(management_router)
app.include_router(vnpay_router)


@app.get("/")
def home(request: Request):
    if "text/html" in request.headers.get("accept", ""):
        return RedirectResponse("/index.html")
    return {
        "message": "Clothes Store API running"
    }

app.mount("/", StaticFiles(directory=Path(__file__).resolve().parents[2] / "frontend", html=True), name="frontend")
