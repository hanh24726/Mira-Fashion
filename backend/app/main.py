
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.responses import JSONResponse
from mysql.connector import Error as DatabaseError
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
        if (origin and origin not in ORIGINS and origin != str(request.base_url).rstrip("/")) or request.headers.get("X-Store-Request") != "1":
            return JSONResponse({"detail": "Yêu cầu chưa được xác minh."}, status_code=403)
    result = await call_next(request)
    if request.url.path.startswith(("/api/account", "/api/admin", "/api/auth", "/api/orders", "/api/cart")):
        result.headers["Cache-Control"] = "no-store"
    return result


@app.exception_handler(DatabaseError)
async def database_error(request, exc):
    return JSONResponse({"detail": "Dịch vụ dữ liệu tạm thời chưa sẵn sàng."}, status_code=503)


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
