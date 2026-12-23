from decimal import ROUND_FLOOR, Decimal
from time import sleep
from typing import Literal
from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import Field
from mysql.connector import Error as DatabaseError, IntegrityError
from .auth import Contact, Payload
from ..services.accounts import identity, transaction

router = APIRouter(prefix="/api", tags=["Shopping"])
STATES = {"pending": "Chờ duyệt", "approved": "Đã duyệt", "shipping": "Đang giao",
          "completed": "Hoàn tất", "cancelled": "Đã hủy"}


class Quantity(Payload):
    quantity: int = Field(ge=1, le=9999)


class Item(Quantity):
    variant_id: int = Field(gt=0)


class Checkout(Contact):
    customer_note: str = Field(default="", max_length=1000)
    phone: str = Field(min_length=8, max_length=25)
    address: str = Field(min_length=3, max_length=500, pattern=r"\S")
    promotion: str = Field(default="", max_length=64)
    request_key: str = Field(min_length=16, max_length=64, pattern=r"^[A-Za-z0-9-]+$")
    method: Literal["cod", "vnpay"] = "cod"
    variant_ids: list[int] | None = None


class Cancellation(Payload):
    reason: str = Field(default="", max_length=500)


class Review(Payload):
    order_item_id: int = Field(gt=0)
    rating: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=2000)


def check_sale(row, quantity):
    if not row or not row["active"] or not row["listed"]:
        raise HTTPException(409, "Sản phẩm hiện không thể đặt hàng.")
    if row["stock"] < quantity:
        raise HTTPException(409, "Số lượng sản phẩm không đủ trong kho.")


VARIANT_COLUMNS = ("v.id AS variant_id,v.product_id,v.color,v.size,v.stock,p.name,p.price,p.image_url,"
                   "COALESCE(s.active,1) AS active,"
                   "(JSON_CONTAINS(p.colors,JSON_QUOTE(v.color)) AND "
                   "JSON_CONTAINS(p.sizes,JSON_QUOTE(v.size))) AS listed")
VARIANT_TABLES = (" FROM product_variants v JOIN products p ON p.id=v.product_id "
                  "LEFT JOIN product_sales_status s ON s.product_id=p.id ")


@router.get("/products/{product_id}/availability")
def availability(product_id: int):
    with transaction() as cur:
        cur.execute("SELECT COALESCE(s.active,1) AS active FROM products p LEFT JOIN product_sales_status s "
                    "ON s.product_id=p.id WHERE p.id=%s", (product_id,))
        product = cur.fetchone()
        if not product:
            raise HTTPException(404, "Không tìm thấy sản phẩm.")
        cur.execute("SELECT " + VARIANT_COLUMNS + VARIANT_TABLES + "WHERE p.id=%s ORDER BY v.id", (product_id,))
        return {"active": bool(product["active"]), "variants": [v for v in cur.fetchall() if v["listed"]]}


def cart_rows(cur, user_id, lock=False):
    cur.execute("SELECT " + VARIANT_COLUMNS + ",ci.quantity" + VARIANT_TABLES +
                "JOIN cart_items ci ON ci.variant_id=v.id JOIN carts c ON c.id=ci.cart_id "
                "WHERE c.user_id=%s ORDER BY v.id" + (" FOR UPDATE" if lock else ""), (user_id,))
    return cur.fetchall()


def used_promotion_slots(cur, promotion_id):
    # A locking read sees redemptions committed by the previous holder of the
    # promotion lock, even when this transaction already has a read snapshot.
    cur.execute("SELECT id FROM orders WHERE promotion_id=%s AND status<>'cancelled' FOR UPDATE",(promotion_id,))
    return len(cur.fetchall())


@router.get("/cart")
def cart(request: Request):
    with transaction() as cur:
        rows = cart_rows(cur, identity(cur, request)["id"])
        return {"items":rows, "subtotal":sum(r["price"] * r["quantity"] for r in rows)}


@router.post("/cart/items")
def add(data: Item, request: Request):
    with transaction() as cur:
        user = identity(cur, request, lock=True)
        cur.execute("INSERT INTO carts(user_id) VALUES(%s) ON DUPLICATE KEY UPDATE id=LAST_INSERT_ID(id)", (user["id"],))
        cart_id = cur.lastrowid
        cur.execute("SELECT " + VARIANT_COLUMNS + VARIANT_TABLES + "WHERE v.id=%s FOR UPDATE", (data.variant_id,))
        variant = cur.fetchone()
        cur.execute("SELECT quantity FROM cart_items WHERE cart_id=%s AND variant_id=%s", (cart_id, data.variant_id))
        prior = cur.fetchone()
        quantity = data.quantity + (prior["quantity"] if prior else 0)
        check_sale(variant, quantity)
        if quantity > 9999:
            raise HTTPException(422, "Số lượng vượt giới hạn.")
        cur.execute("INSERT INTO cart_items(cart_id,variant_id,quantity) VALUES(%s,%s,%s) "
                    "ON DUPLICATE KEY UPDATE quantity=VALUES(quantity)", (cart_id,data.variant_id,quantity))
        cur.execute("SELECT COALESCE(SUM(quantity),0) AS total FROM cart_items WHERE cart_id=%s",(cart_id,))
        cart_count=int(cur.fetchone()["total"])
    return {"message":"Đã thêm vào giỏ hàng.","cart_count":cart_count}


@router.patch("/cart/items/{variant_id}")
def update(variant_id: int, data: Quantity, request: Request):
    with transaction() as cur:
        user = identity(cur, request, lock=True)
        row = next((r for r in cart_rows(cur,user["id"],True) if r["variant_id"] == variant_id), None)
        if not row:
            raise HTTPException(404,"Không tìm thấy mục trong giỏ.")
        check_sale(row,data.quantity)
        cur.execute("UPDATE cart_items ci JOIN carts c ON c.id=ci.cart_id SET ci.quantity=%s "
                    "WHERE c.user_id=%s AND ci.variant_id=%s", (data.quantity,user["id"],variant_id))
    return {"message":"Đã cập nhật giỏ hàng."}


@router.delete("/cart/items/{variant_id}")
def remove(variant_id: int, request: Request):
    with transaction() as cur:
        user = identity(cur, request, lock=True)
        cur.execute("DELETE ci FROM cart_items ci JOIN carts c ON c.id=ci.cart_id WHERE c.user_id=%s AND ci.variant_id=%s",
                    (user["id"], variant_id))
    return {"message":"Đã xóa khỏi giỏ hàng."}


@router.get("/promotions")
def available_promotions(request: Request):
    with transaction() as cur:
        user = identity(cur,request)
        cur.execute("SELECT p.id,p.code,p.kind,p.amount,p.minimum,p.starts_at,p.ends_at,p.usage_limit,p.active, "
                    "(SELECT COUNT(*) FROM promotion_claims c WHERE c.promotion_id=p.id) AS claimed_count, "
                    "(SELECT COUNT(*) FROM orders o WHERE o.promotion_id=p.id AND o.status<>'cancelled') AS used_count, "
                    "EXISTS(SELECT 1 FROM promotion_claims c WHERE c.promotion_id=p.id AND c.user_id=%s) AS saved, "
                    "0 AS used "
                    "FROM promotions p WHERE p.active=1 AND p.starts_at<=UTC_TIMESTAMP() "
                    "AND p.ends_at>UTC_TIMESTAMP() ORDER BY p.id DESC",(user["id"],))
        return cur.fetchall()


@router.post("/promotions/{promotion_id}/claim", status_code=201)
def claim_promotion(promotion_id: int, request: Request):
    with transaction() as cur:
        user = identity(cur,request,lock=True)
        # The promotion row serializes claims and redemptions for this code.
        cur.execute("SELECT id,usage_limit FROM promotions WHERE id=%s AND active=1 "
                    "AND starts_at<=UTC_TIMESTAMP() AND ends_at>UTC_TIMESTAMP() FOR UPDATE",(promotion_id,))
        promo = cur.fetchone()
        if not promo:
            raise HTTPException(404,"Mã khuyến mãi không còn khả dụng.")
        cur.execute("SELECT id FROM promotion_claims WHERE promotion_id=%s AND user_id=%s",(promotion_id,user["id"]))
        if cur.fetchone():
            raise HTTPException(409,"Bạn đã lưu mã này.")
        if used_promotion_slots(cur,promotion_id) >= promo["usage_limit"]:
            raise HTTPException(409,"Mã khuyến mãi đã hết lượt.")
        cur.execute("INSERT INTO promotion_claims(promotion_id,user_id) VALUES(%s,%s)",(promotion_id,user["id"]))
        return {"message":"Đã lưu mã giảm giá vào tài khoản."}


def discount_for(cur, code, subtotal, user_id):
    if not code.strip():
        return None, 0
    cur.execute("SELECT * FROM promotions WHERE code=%s AND active=1 AND starts_at<=UTC_TIMESTAMP() "
                "AND ends_at>UTC_TIMESTAMP() AND minimum<=%s FOR UPDATE", (code.strip(),subtotal))
    promo = cur.fetchone()
    if not promo:
        raise HTTPException(409, "Mã khuyến mãi không áp dụng được.")
    if used_promotion_slots(cur,promo["id"]) >= promo["usage_limit"]:
        raise HTTPException(409,"Mã khuyến mãi đã hết lượt.")
    # Saving a code is reusable. The shared limit is counted from orders.
    cur.execute("SELECT id FROM promotion_claims WHERE promotion_id=%s AND user_id=%s FOR UPDATE",
                (promo["id"],user_id))
    claim = cur.fetchone()
    if not claim:
        raise HTTPException(409,"Vui lòng lưu mã giảm giá trước khi đặt hàng.")
    amount = promo["amount"]
    if promo["kind"] == "percent":
        amount = (subtotal * amount / Decimal(100)).to_integral_value(rounding=ROUND_FLOOR)
    return promo["id"], min(amount,subtotal)


def order_detail(cur, oid, user_id=None, lock=False, include_reviews=True):
    clause = "o.id=%s" if user_id is None else "o.id=%s AND o.user_id=%s"
    cur.execute("SELECT o.*,p.method,p.status AS payment_status FROM orders o JOIN payments p ON p.order_id=o.id "
                "WHERE " + clause + (" FOR UPDATE" if lock else ""), (oid,) if user_id is None else (oid,user_id))
    order = cur.fetchone()
    if not order:
        raise HTTPException(404,"Không tìm thấy đơn hàng.")
    review_column = "r.id AS review_id" if include_reviews else "NULL AS review_id"
    review_join = "LEFT JOIN reviews r ON r.order_item_id=i.id " if include_reviews else ""
    cur.execute("SELECT i.*,v.product_id,p.image_url," + review_column +
                " FROM order_items i JOIN product_variants v ON v.id=i.variant_id "
                "JOIN products p ON p.id=v.product_id " + review_join +
                "WHERE i.order_id=%s ORDER BY i.variant_id", (oid,))
    order["items"] = cur.fetchall()
    cur.execute("SELECT status,reason,created_at FROM order_status_history WHERE order_id=%s ORDER BY id", (oid,))
    order["history"] = cur.fetchall()
    return order


@router.post("/orders")
def checkout(data: Checkout, request: Request):
    # Replay the whole transaction with the same idempotency key after a lock conflict.
    for attempt in range(3):
        try:
            return place_order(data, request)
        except DatabaseError as exc:
            if exc.errno not in (1205, 1213):
                raise
            if attempt == 2:
                raise HTTPException(409, "Tồn kho đang được cập nhật. Vui lòng thử đặt lại.") from None
            sleep(0.04 * (attempt + 1))


def place_order(data: Checkout, request: Request):
    if data.method == "vnpay":
        from ..services.vnpay import configured
        if not configured():
            raise HTTPException(503, "VNPAY chưa được cấu hình. Vui lòng chọn COD.")
    with transaction() as cur:
        user = identity(cur,request,lock=True)
        # identity(..., lock=True) serializes checkout by this user. Locking a
        # missing order here also locks the index gap used by unrelated buyers.
        cur.execute("SELECT id FROM orders WHERE user_id=%s AND request_key=%s", (user["id"],data.request_key))
        prior = cur.fetchone()
        if prior:
            return order_detail(cur,prior["id"],user["id"])
        rows = cart_rows(cur,user["id"],True)
        if not rows:
            raise HTTPException(409,"Giỏ hàng đang trống.")
        if data.variant_ids is not None:
            selected = set(data.variant_ids)
            if not selected or len(selected) != len(data.variant_ids) or any(v <= 0 for v in selected):
                raise HTTPException(422,"Vui lòng chọn sản phẩm hợp lệ.")
            rows = [row for row in rows if row["variant_id"] in selected]
            if len(rows) != len(selected):
                raise HTTPException(409,"Sản phẩm đã chọn không còn trong giỏ hàng.")
        for row in rows:
            check_sale(row,row["quantity"])
        subtotal = sum(row["quantity"]*row["price"] for row in rows)
        promo,discount = discount_for(cur,data.promotion,subtotal,user["id"])
        cur.execute("INSERT INTO orders(user_id,request_key,status,recipient,phone,address,subtotal,discount,total,promotion_id,customer_note) "
                    "VALUES(%s,%s,'pending',%s,%s,%s,%s,%s,%s,%s,%s)", (user["id"],data.request_key,data.name.strip(),
                    data.phone,data.address.strip(),subtotal,discount,subtotal-discount,promo,data.customer_note.strip()))
        oid = cur.lastrowid
        for row in rows:
            cur.execute("UPDATE product_variants SET stock=stock-%s WHERE id=%s", (row["quantity"],row["variant_id"]))
            cur.execute("INSERT INTO order_items(order_id,variant_id,name,color,size,unit_price,quantity) "
                        "VALUES(%s,%s,%s,%s,%s,%s,%s)", (oid,row["variant_id"],row["name"],row["color"],
                        row["size"],row["price"],row["quantity"]))
        cur.execute("INSERT INTO payments(order_id,method) VALUES(%s,%s)", (oid,data.method))
        cur.execute("INSERT INTO order_status_history(order_id,actor_id,status) VALUES(%s,%s,'pending')", (oid,user["id"]))
        placeholders=",".join(["%s"] * len(rows))
        cur.execute("DELETE ci FROM cart_items ci JOIN carts c ON c.id=ci.cart_id "
                    f"WHERE c.user_id=%s AND ci.variant_id IN ({placeholders})",
                    (user["id"], *(row["variant_id"] for row in rows)))
        return order_detail(cur,oid,user["id"])


@router.get("/orders")
def orders(request: Request, page: int = Query(1,ge=1),
           status: Literal["pending","approved","shipping","completed","cancelled"] | None = None):
    with transaction() as cur:
        user = identity(cur,request)
        clause = " AND status=%s" if status else ""
        cur.execute("SELECT id,status,total,created_at FROM orders WHERE user_id=%s" + clause +
                    " ORDER BY id DESC LIMIT 30 OFFSET %s",
                    (user["id"], status, (page-1)*30) if status else (user["id"], (page-1)*30))
        rows = cur.fetchall()
        if rows:
            ids = [row["id"] for row in rows]
            placeholders = ",".join(["%s"] * len(ids))
            cur.execute("SELECT i.order_id,i.name,i.color,i.size,i.quantity,i.unit_price,p.image_url,v.product_id "
                        "FROM order_items i JOIN product_variants v ON v.id=i.variant_id "
                        "JOIN products p ON p.id=v.product_id WHERE i.order_id IN (" + placeholders + ") "
                        "ORDER BY i.id", ids)
            for row in rows:
                row["items"] = []
            by_id = {row["id"]: row for row in rows}
            for item in cur.fetchall():
                by_id[item["order_id"]]["items"].append(item)
        return rows


@router.get("/orders/{oid}")
def order(oid: int, request: Request):
    with transaction() as cur:
        return order_detail(cur,oid,identity(cur,request)["id"])


def cancel(cur,order,actor,reason):
    if order["status"] not in {"pending","approved"}:
        raise HTTPException(409,"Đơn hàng không còn ở trạng thái được hủy.")
    if order["method"] == "vnpay" and order["payment_status"] == "paid":
        raise HTTPException(409,"Đơn đã thanh toán VNPAY. Vui lòng liên hệ cửa hàng để hoàn tiền.")
    for item in order["items"]:
        cur.execute("UPDATE product_variants SET stock=stock+%s WHERE id=%s", (item["quantity"],item["variant_id"]))
    cur.execute("UPDATE orders SET status='cancelled' WHERE id=%s", (order["id"],))
    cur.execute("INSERT INTO order_status_history(order_id,actor_id,status,reason) VALUES(%s,%s,'cancelled',%s)",
                (order["id"],actor,reason.strip() or None))


@router.post("/orders/{oid}/cancel")
def cancel_order(oid: int, data: Cancellation, request: Request):
    with transaction() as cur:
        user = identity(cur,request,lock=True)
        cancel(cur,order_detail(cur,oid,user["id"],True),user["id"],data.reason)
    return {"message":"Đã hủy đơn hàng."}


@router.get("/products/{product_id}/reviews")
def reviews(product_id: int, page: int = Query(1,ge=1)):
    with transaction() as cur:
        cur.execute("SELECT r.rating,r.comment,r.created_at,u.name AS reviewer FROM reviews r "
                    "JOIN accounts u ON u.id=r.user_id WHERE r.product_id=%s ORDER BY r.id DESC LIMIT 30 OFFSET %s",
                    (product_id,(page-1)*30))
        return cur.fetchall()


@router.get("/products/{product_id}/reviews/summary")
def review_summary(product_id: int):
    with transaction() as cur:
        cur.execute("SELECT COUNT(*) AS count,COALESCE(AVG(rating),0) AS average FROM reviews WHERE product_id=%s",(product_id,))
        summary=cur.fetchone()
        cur.execute("SELECT rating,COUNT(*) AS total FROM reviews WHERE product_id=%s GROUP BY rating",(product_id,))
        summary["ratings"]={str(n):0 for n in range(1,6)}
        for row in cur.fetchall():
            summary["ratings"][str(row["rating"])]=row["total"]
        return summary


@router.post("/products/{product_id}/reviews", status_code=201)
def review(product_id: int, data: Review, request: Request):
    with transaction() as cur:
        user = identity(cur,request,lock=True)
        cur.execute("SELECT i.id FROM order_items i JOIN orders o ON o.id=i.order_id "
                    "JOIN product_variants v ON v.id=i.variant_id WHERE i.id=%s AND o.user_id=%s "
                    "AND o.status='completed' AND v.product_id=%s FOR UPDATE",
                    (data.order_item_id,user["id"],product_id))
        if not cur.fetchone():
            raise HTTPException(403,"Chỉ có thể đánh giá sản phẩm trong đơn hàng đã hoàn tất.")
        try:
            cur.execute("INSERT INTO reviews(user_id,product_id,order_item_id,rating,comment) VALUES(%s,%s,%s,%s,%s)",
                        (user["id"],product_id,data.order_item_id,data.rating,data.comment.strip()))
        except IntegrityError as exc:
            if exc.errno == 1062:
                raise HTTPException(409,"Bạn đã đánh giá sản phẩm trong lần mua này.") from None
            raise
    return {"message":"Đã lưu đánh giá."}
