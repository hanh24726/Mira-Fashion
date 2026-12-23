import os
import secrets
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse

from ..services.accounts import identity, transaction
from ..services import vnpay

router = APIRouter(prefix="/api/vnpay", tags=["VNPAY"])


@router.get("/config")
def config():
    return {"available": vnpay.configured()}


@router.post("/orders/{oid}")
def create_payment(oid: int, request: Request):
    if not vnpay.configured():
        raise HTTPException(503, "VNPAY chưa được cấu hình.")
    with transaction() as cur:
        user = identity(cur, request, lock=True)
        cur.execute("SELECT o.id,o.total,o.status,p.method,p.status AS payment_status,"
                    "p.vnpay_ref,p.vnpay_created_at FROM orders o JOIN payments p ON p.order_id=o.id "
                    "WHERE o.id=%s AND o.user_id=%s FOR UPDATE", (oid,user["id"]))
        order = cur.fetchone()
        if not order or order["method"] != "vnpay":
            raise HTTPException(404, "Không tìm thấy đơn VNPAY.")
        if order["status"] != "pending" or order["payment_status"] != "unpaid":
            raise HTTPException(409, "Đơn hàng không còn chờ thanh toán.")
        ref, created = order["vnpay_ref"], order["vnpay_created_at"]
        if not ref:
            ref = secrets.token_hex(12)
            cur.execute("UPDATE payments SET vnpay_ref=%s,vnpay_created_at=UTC_TIMESTAMP() WHERE order_id=%s",
                        (ref,oid))
            cur.execute("SELECT vnpay_created_at FROM payments WHERE order_id=%s", (oid,))
            created = cur.fetchone()["vnpay_created_at"]
        if datetime.utcnow() >= created + timedelta(minutes=15):
            raise HTTPException(409, "Phiên thanh toán đã hết hạn. Vui lòng hủy đơn và đặt lại.")
        url = vnpay.payment_url(ref, order["total"], request.client.host if request.client else "127.0.0.1", created)
        return {"payment_url": url}


def process(params):
    """Apply only authenticated gateway results, once, under a row lock."""
    if not vnpay.configured() or not vnpay.verify(params):
        return "97", "Invalid signature", None
    if params.get("vnp_TmnCode") != os.environ["VNPAY_TMN_CODE"]:
        return "97", "Invalid merchant", None
    ref = params.get("vnp_TxnRef", "")
    with transaction() as cur:
        cur.execute("SELECT o.id,o.total,o.status,p.status AS payment_status,p.method "
                    "FROM payments p JOIN orders o ON o.id=p.order_id WHERE p.vnpay_ref=%s FOR UPDATE", (ref,))
        order = cur.fetchone()
        if not order or order["method"] != "vnpay":
            return "01", "Order not found", None
        if params.get("vnp_Amount") != str(int(order["total"] * 100)):
            return "04", "Invalid amount", None
        if order["payment_status"] == "paid":
            return "02", "Already confirmed", order["id"]
        success = params.get("vnp_ResponseCode") == "00" and params.get("vnp_TransactionStatus") == "00"
        if success:
            cur.execute("UPDATE payments SET status='paid',paid_at=UTC_TIMESTAMP(),vnpay_transaction_no=%s "
                        "WHERE order_id=%s", (params.get("vnp_TransactionNo"),order["id"]))
        # Failed attempts remain pending so the customer can cancel the order.
        return "00", "Confirmed", order["id"]


def parameters(request):
    pairs = list(request.query_params.multi_items())
    if len({k for k, _ in pairs}) != len(pairs):
        raise HTTPException(400, "Tham số không hợp lệ.")
    return dict(pairs)


@router.get("/ipn")
def ipn(request: Request):
    code, message, _ = process(parameters(request))
    return {"RspCode": code, "Message": message}


@router.get("/return")
def payment_return(request: Request):
    params = parameters(request)
    if (not vnpay.configured() or not vnpay.verify(params)
            or params.get("vnp_TmnCode") != os.environ["VNPAY_TMN_CODE"]):
        return RedirectResponse("/pages/orders.html?payment=invalid", status_code=303)
    # Only the server-to-server IPN changes payment status.
    with transaction() as cur:
        cur.execute("SELECT p.order_id,o.total FROM payments p JOIN orders o ON o.id=p.order_id "
                    "WHERE p.vnpay_ref=%s AND p.method='vnpay'", (params.get("vnp_TxnRef",""),))
        order = cur.fetchone()
    if not order or params.get("vnp_Amount") != str(int(order["total"] * 100)):
        return RedirectResponse("/pages/orders.html?payment=invalid", status_code=303)
    return RedirectResponse(f"/pages/orders.html?id={order['order_id']}&payment=checked", status_code=303)
