import json
from datetime import date, datetime, timedelta, timezone
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query, Request
from mysql.connector import IntegrityError
from pydantic import Field, HttpUrl, field_validator
from .auth import Payload
from .shop import STATES, cancel, order_detail
from ..services.accounts import identity, transaction
from ..services.product_service import normalize_product

router = APIRouter(prefix="/api/admin", tags=["Administration"])

PRODUCT_SORTS = {
    "newest": "p.id DESC",
    "stock_desc": "COALESCE(v.stock,0) DESC, p.id DESC",
    "stock_asc": "COALESCE(v.stock,0) ASC, p.id DESC",
    "category": "c.name ASC, p.name ASC, p.id ASC",
    "name_asc": "p.name ASC, p.id ASC",
    "name_desc": "p.name DESC, p.id DESC",
}


@router.get("/products")
def admin_products(request: Request, page: int = Query(1, ge=1), limit: int = Query(12, ge=1, le=100),
                   search: str = Query("", max_length=200), category_id: int | None = Query(None, ge=1),
                   sort: Literal["newest", "stock_desc", "stock_asc", "category", "name_asc", "name_desc"] = "newest"):
    filters, params = [], []
    if search.strip():
        filters.append("(p.name LIKE %s OR p.id = %s)")
        params.extend((f"%{search.strip()}%", int(search) if search.strip().isdigit() else 0))
    if category_id is not None:
        filters.append("p.category_id = %s")
        params.append(category_id)
    where = " WHERE " + " AND ".join(filters) if filters else ""
    with transaction() as cur:
        identity(cur, request, admin=True)
        cur.execute("SELECT COUNT(*) AS total FROM products p" + where, tuple(params))
        total = cur.fetchone()["total"]
        cur.execute("SELECT p.id,p.category_id,p.name,p.price,p.brand,p.image_url,p.colors,p.sizes,"
                    "c.name AS category_name,COALESCE(s.active,1) AS active,COALESCE(v.stock,0) AS stock "
                    "FROM products p JOIN categories c ON c.id=p.category_id "
                    "LEFT JOIN product_sales_status s ON s.product_id=p.id "
                    "LEFT JOIN (SELECT pv.product_id,SUM(pv.stock) AS stock FROM product_variants pv "
                    "JOIN products pp ON pp.id=pv.product_id "
                    "WHERE JSON_CONTAINS(pp.colors,JSON_QUOTE(pv.color)) "
                    "AND JSON_CONTAINS(pp.sizes,JSON_QUOTE(pv.size)) GROUP BY pv.product_id) v "
                    "ON v.product_id=p.id" + where + " ORDER BY " + PRODUCT_SORTS[sort] + " LIMIT %s OFFSET %s",
                    tuple(params + [limit, (page - 1) * limit]))
        rows = cur.fetchall()
    return {"total": total, "page": page, "total_pages": (total + limit - 1) // limit,
            "products": [normalize_product(row) for row in rows]}


class Product(Payload):
    name: str = Field(min_length=1,max_length=1000,pattern=r"\S")
    category_id: int = Field(gt=0)
    price: int = Field(gt=0,lt=10**15)
    image_url: HttpUrl | None = None
    brand: str = Field(default="",max_length=255)
    colors: list[str] = Field(min_length=1,max_length=150)
    sizes: list[str] = Field(min_length=1,max_length=150)
    active: bool

    @field_validator("colors","sizes")
    @classmethod
    def options(cls,values):
        values = [v.strip() for v in values]
        if any(not v or len(v)>180 for v in values) or len(set(values)) != len(values):
            raise ValueError("Tùy chọn không hợp lệ.")
        return values


class Stock(Payload):
    color: str = Field(min_length=1,max_length=180)
    size: str = Field(min_length=1,max_length=180)
    stock: int = Field(ge=0,le=2**31-1)


class TotalStock(Payload):
    stock: int = Field(ge=0, le=2**31-1)


@router.post("/products/{pid}/total-stock")
def replace_total_stock(pid: int, data: TotalStock, request: Request):
    with transaction() as cur:
        identity(cur, request, admin=True, lock=True)
        cur.execute("SELECT colors,sizes FROM products WHERE id=%s FOR UPDATE", (pid,))
        product = cur.fetchone()
        if not product:
            raise HTTPException(404, "Không tìm thấy sản phẩm.")
        colors, sizes = (json.loads(product[k]) if isinstance(product[k], str) else product[k] for k in ("colors", "sizes"))
        if not colors or not sizes:
            raise HTTPException(422, "Vui lòng thêm màu và size trước.")
        cur.execute("SELECT id,color,size,stock FROM product_variants WHERE product_id=%s ORDER BY id FOR UPDATE", (pid,))
        variants = [v for v in cur.fetchall() if v['color'] in colors and v['size'] in sizes]
        if not variants:
            cur.execute("INSERT INTO product_variants(product_id,color,size,stock) VALUES(%s,%s,%s,%s)",
                        (pid, colors[0], sizes[0], data.stock))
        else:
            old = sum(v['stock'] for v in variants)
            weights = [v['stock'] for v in variants] if old else [1] * len(variants)
            total = sum(weights)
            amounts = [data.stock * w // total for w in weights]
            remainder = data.stock - sum(amounts)
            order = sorted(range(len(variants)), key=lambda i: -(data.stock * weights[i] % total))
            for i in order[:remainder]:
                amounts[i] += 1
            for variant, amount in zip(variants, amounts):
                cur.execute("UPDATE product_variants SET stock=%s WHERE id=%s", (amount, variant['id']))
    return {"message": "Đã cập nhật tồn kho sản phẩm", "stock": data.stock}


def save_product(data, request, pid=None):
    with transaction() as cur:
        identity(cur,request,admin=True,lock=True)
        cur.execute("SELECT id FROM categories WHERE id=%s",(data.category_id,))
        if not cur.fetchone():
            raise HTTPException(422,"Danh mục không tồn tại.")
        values = (data.category_id,data.name.strip(),data.price,data.brand.strip() or None,
                  str(data.image_url) if data.image_url else None,json.dumps(data.colors),json.dumps(data.sizes))
        if pid is None:
            cur.execute("INSERT INTO products(category_id,name,price,brand,image_url,colors,sizes,tiki_product_id) "
                        "VALUES(%s,%s,%s,%s,%s,%s,%s,%s)", (*values,"local-"+uuid4().hex))
            pid = cur.lastrowid
        else:
            cur.execute("SELECT id FROM products WHERE id=%s FOR UPDATE",(pid,))
            if not cur.fetchone():
                raise HTTPException(404,"Không tìm thấy sản phẩm.")
            cur.execute("UPDATE products SET category_id=%s,name=%s,price=%s,brand=%s,image_url=%s,colors=%s,sizes=%s "
                        "WHERE id=%s", (*values,pid))
        cur.execute("INSERT INTO product_sales_status VALUES(%s,%s) ON DUPLICATE KEY UPDATE active=VALUES(active)",
                    (pid,data.active))
        return {"id":pid}


@router.post("/products",status_code=201)
def create_product(data: Product, request: Request):
    return save_product(data,request)


@router.patch("/products/{pid}")
def edit_product(pid: int, data: Product, request: Request):
    return save_product(data,request,pid)


@router.delete("/products/{pid}")
def delete_product(pid: int, request: Request):
    with transaction() as cur:
        identity(cur, request, admin=True, lock=True)
        cur.execute("SELECT id FROM products WHERE id=%s FOR UPDATE", (pid,))
        if not cur.fetchone():
            raise HTTPException(404, "Không tìm thấy sản phẩm.")
        cur.execute("SELECT 1 FROM order_items i JOIN product_variants v ON v.id=i.variant_id "
                    "WHERE v.product_id=%s LIMIT 1", (pid,))
        if cur.fetchone():
            raise HTTPException(409, "Sản phẩm đã có đơn hàng. Hãy chuyển sang Ngừng bán để giữ lịch sử đơn hàng.")
        cur.execute("SELECT 1 FROM reviews WHERE product_id=%s LIMIT 1", (pid,))
        if cur.fetchone():
            raise HTTPException(409, "Sản phẩm đã có đánh giá. Hãy chuyển sang Ngừng bán để giữ lịch sử đánh giá.")
        cur.execute("DELETE ci FROM cart_items ci JOIN product_variants v ON v.id=ci.variant_id WHERE v.product_id=%s", (pid,))
        cur.execute("DELETE FROM product_variants WHERE product_id=%s", (pid,))
        cur.execute("DELETE FROM product_sales_status WHERE product_id=%s", (pid,))
        cur.execute("DELETE FROM products WHERE id=%s", (pid,))
    return {"message": "Đã xóa sản phẩm."}


@router.post("/products/{pid}/stock")
def inventory(pid: int, data: Stock, request: Request):
    with transaction() as cur:
        identity(cur,request,admin=True,lock=True)
        cur.execute("SELECT JSON_CONTAINS(colors,JSON_QUOTE(%s)) AND JSON_CONTAINS(sizes,JSON_QUOTE(%s)) AS valid "
                    "FROM products WHERE id=%s FOR UPDATE",(data.color,data.size,pid))
        row = cur.fetchone()
        if not row or not row["valid"]:
            raise HTTPException(422,"Màu hoặc size không thuộc sản phẩm.")
        cur.execute("INSERT INTO product_variants(product_id,color,size,stock) VALUES(%s,%s,%s,%s) "
                    "ON DUPLICATE KEY UPDATE stock=VALUES(stock)",(pid,data.color,data.size,data.stock))
    return {"message":"Đã cập nhật tồn kho."}


class Category(Payload):
    name: str = Field(min_length=1,max_length=255,pattern=r"\S")
    parent_id: int | None = Field(default=None, gt=0)


def save_category(data,request,cid=None):
    name = data.name.strip()
    if "/" in name:
        raise HTTPException(422,"Tên danh mục không được chứa dấu phân cấp.")
    with transaction() as cur:
        identity(cur,request,admin=True,lock=True)
        cur.execute("SELECT id,name,path,parent_id FROM categories ORDER BY id FOR UPDATE")
        nodes = {r["id"]:r for r in cur.fetchall()}
        parent = nodes.get(data.parent_id)
        if data.parent_id is not None and not parent:
            raise HTTPException(422,"Không tìm thấy danh mục cha.")
        path = parent["path"] + " / " + name if parent else name
        if len(path)>1000:
            raise HTTPException(422,"Đường dẫn danh mục quá dài.")
        try:
            if cid is None:
                cur.execute("INSERT INTO categories(name,path,parent_id) VALUES(%s,%s,%s)", (name,path,data.parent_id))
                return {"id":cur.lastrowid}
            if cid not in nodes:
                raise HTTPException(404,"Không tìm thấy danh mục.")
            ancestor = parent
            while ancestor is not None:
                if ancestor["id"] == cid:
                    raise HTTPException(409,"Danh mục cha tạo thành vòng lặp.")
                ancestor = nodes.get(ancestor["parent_id"])
            cur.execute("UPDATE categories SET name=%s,parent_id=%s,path=%s WHERE id=%s",(name,data.parent_id,path,cid))
            pending = [(cid,path)]
            while pending:
                node, base = pending.pop()
                for child in nodes.values():
                    if child["parent_id"] == node:
                        new_path = base + " / " + child["name"]
                        if len(new_path)>1000:
                            raise HTTPException(422,"Đường dẫn danh mục con quá dài.")
                        cur.execute("UPDATE categories SET path=%s WHERE id=%s",(new_path,child["id"]))
                        pending.append((child["id"],new_path))
        except IntegrityError:
            raise HTTPException(409,"Đường dẫn danh mục đã tồn tại.") from None
        return {"id":cid}


@router.post("/categories",status_code=201)
def create_category(data: Category, request: Request):
    return save_category(data,request)


@router.patch("/categories/{cid}")
def edit_category(cid: int,data: Category,request: Request):
    return save_category(data,request,cid)


@router.delete("/categories/{cid}")
def delete_category(cid: int, request: Request):
    with transaction() as cur:
        identity(cur, request, admin=True, lock=True)
        cur.execute("SELECT parent_id FROM categories WHERE id=%s FOR UPDATE", (cid,))
        row = cur.fetchone()
        if not row:
            raise HTTPException(404, "Không tìm thấy danh mục.")
        cur.execute("SELECT id FROM categories WHERE parent_id=%s LIMIT 1", (cid,))
        if cur.fetchone():
            raise HTTPException(409, "Hãy xóa các danh mục con trước.")
        cur.execute("SELECT id FROM products WHERE category_id=%s LIMIT 1", (cid,))
        if cur.fetchone():
            raise HTTPException(409, "Danh mục đang có sản phẩm. Hãy chuyển sản phẩm sang danh mục khác trước.")
        cur.execute("DELETE FROM categories WHERE id=%s", (cid,))
    return {"message":"Đã xóa danh mục."}


class Promotion(Payload):
    code: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    kind: Literal["percent","fixed"]
    amount: int = Field(gt=0,lt=10**15)
    minimum: int = Field(ge=0,lt=10**15)
    starts_at: datetime
    ends_at: datetime
    usage_limit: int = Field(gt=0,le=2**31-1)
    active: bool


def promotion_result(row):
    # MySQL may expose BOOLEAN/TINYINT or BIT depending on the schema/driver.
    value = row["active"]
    if isinstance(value, (bytes, bytearray)):
        value = int.from_bytes(value, "big")
    row["active"] = value in (True, 1, "1", "true")
    return row


def save_promo(data,request,pid=None):
    if any(dt.tzinfo is None for dt in (data.starts_at,data.ends_at)):
        raise HTTPException(422,"Thời gian cần có múi giờ.")
    if data.ends_at<=data.starts_at or (data.kind=="percent" and data.amount>100):
        raise HTTPException(422,"Giá trị hoặc khoảng thời gian khuyến mãi chưa hợp lệ.")
    values = (data.code.upper(),data.kind,data.amount,data.minimum,
              data.starts_at.astimezone(timezone.utc).replace(tzinfo=None),
              data.ends_at.astimezone(timezone.utc).replace(tzinfo=None),data.usage_limit,data.active)
    with transaction() as cur:
        identity(cur,request,admin=True,lock=True)
        try:
            if pid is None:
                cur.execute("INSERT INTO promotions(code,kind,amount,minimum,starts_at,ends_at,usage_limit,active) "
                            "VALUES(%s,%s,%s,%s,%s,%s,%s,%s)",values)
                return {"id":cur.lastrowid}
            cur.execute("SELECT id FROM promotions WHERE id=%s FOR UPDATE",(pid,))
            if not cur.fetchone():
                raise HTTPException(404,"Không tìm thấy mã.")
            cur.execute("SELECT COUNT(*) AS total FROM orders WHERE promotion_id=%s AND status<>'cancelled'",(pid,))
            if data.usage_limit < cur.fetchone()["total"]:
                raise HTTPException(409,"Giới hạn lượt không thể thấp hơn số đơn đã dùng mã.")
            cur.execute("UPDATE promotions SET code=%s,kind=%s,amount=%s,minimum=%s,starts_at=%s,ends_at=%s,"
                        "usage_limit=%s,active=%s WHERE id=%s",(*values,pid))
        except IntegrityError:
            raise HTTPException(409,"Mã khuyến mãi đã tồn tại.") from None
        return {"id":pid}


@router.get("/promotions")
def promos(request: Request, page: int=Query(1,ge=1)):
    with transaction() as cur:
        identity(cur,request,admin=True)
        cur.execute("SELECT p.*, (SELECT COUNT(*) FROM promotion_claims c WHERE c.promotion_id=p.id) AS claimed_count, "
                    "(SELECT COUNT(*) FROM orders o WHERE o.promotion_id=p.id AND o.status<>'cancelled') AS used_count "
                    "FROM promotions p ORDER BY p.id DESC LIMIT 30 OFFSET %s",((page-1)*30,))
        return [promotion_result(row) for row in cur.fetchall()]


@router.post("/promotions",status_code=201)
def create_promo(data: Promotion, request: Request):
    return save_promo(data,request)


@router.get("/promotions/{pid}")
def promo_detail(pid: int, request: Request):
    with transaction() as cur:
        identity(cur,request,admin=True)
        cur.execute("SELECT p.*, (SELECT COUNT(*) FROM promotion_claims c WHERE c.promotion_id=p.id) AS claimed_count, "
                    "(SELECT COUNT(*) FROM orders o WHERE o.promotion_id=p.id AND o.status<>'cancelled') AS used_count "
                    "FROM promotions p WHERE p.id=%s",(pid,))
        row=cur.fetchone()
        if not row:
            raise HTTPException(404,"Không tìm thấy mã khuyến mại.")
        return promotion_result(row)


@router.delete("/promotions/{pid}")
def delete_promo(pid: int, request: Request):
    with transaction() as cur:
        identity(cur,request,admin=True,lock=True)
        cur.execute("SELECT id FROM promotions WHERE id=%s FOR UPDATE",(pid,))
        if not cur.fetchone():
            raise HTTPException(404,"Không tìm thấy mã khuyến mại.")
        cur.execute("SELECT id FROM orders WHERE promotion_id=%s LIMIT 1",(pid,))
        if cur.fetchone():
            raise HTTPException(409,"Mã đã gắn với đơn hàng. Hãy tắt kích hoạt để giữ lịch sử.")
        cur.execute("DELETE FROM promotion_claims WHERE promotion_id=%s",(pid,))
        cur.execute("DELETE FROM promotions WHERE id=%s",(pid,))
    return {"message":"Đã xóa mã khuyến mại."}


class PromoActivation(Payload):
    active: bool


@router.patch("/promotions/{pid}/activation")
def set_promo_activation(pid: int, data: PromoActivation, request: Request):
    with transaction() as cur:
        identity(cur,request,admin=True,lock=True)
        cur.execute("SELECT id FROM promotions WHERE id=%s FOR UPDATE",(pid,))
        if not cur.fetchone():
            raise HTTPException(404,"Không tìm thấy mã khuyến mại.")
        cur.execute("UPDATE promotions SET active=%s WHERE id=%s",(data.active,pid))
        cur.execute("SELECT active FROM promotions WHERE id=%s",(pid,))
        active = promotion_result(cur.fetchone())["active"]
    return {"active":active,"message":"Đã kích hoạt mã." if active else "Đã tạm dừng mã."}


@router.patch("/promotions/{pid}")
def edit_promo(pid: int,data: Promotion,request: Request):
    return save_promo(data,request,pid)


class Transition(Payload):
    status: Literal["approved","shipping","completed","cancelled"]
    reason: str = Field(default="",max_length=500)
    cash_received: bool = False


@router.get("/orders")
def orders(request: Request,status: str="",page: int=Query(1,ge=1)):
    if status and status not in STATES:
        raise HTTPException(422,"Trạng thái không hợp lệ.")
    with transaction() as cur:
        identity(cur,request,admin=True)
        cur.execute("SELECT id,user_id,recipient,total,status,created_at FROM orders WHERE (%s='' OR status=%s) "
                    "ORDER BY id DESC LIMIT 30 OFFSET %s",(status,status,(page-1)*30))
        return cur.fetchall()


@router.get("/orders/{oid}")
def detail(oid: int,request: Request):
    with transaction() as cur:
        identity(cur,request,admin=True)
        return order_detail(cur,oid,include_reviews=False)


@router.patch("/orders/{oid}")
def transition(oid: int,data: Transition,request: Request):
    with transaction() as cur:
        user = identity(cur,request,admin=True,lock=True)
        order = order_detail(cur,oid,lock=True,include_reviews=False)
        if order["method"] == "vnpay" and order["payment_status"] != "paid" and data.status != "cancelled":
            raise HTTPException(409,"Đơn VNPAY chưa được thanh toán.")
        if data.status=="cancelled":
            cancel(cur,order,user["id"],data.reason)
        elif {"pending":"approved","approved":"shipping","shipping":"completed"}.get(order["status"]) == data.status:
            if data.status=="completed":
                if order["method"] == "cod" and not data.cash_received:
                    raise HTTPException(409,"Cần xác nhận đã thu tiền COD.")
                if order["method"] == "cod":
                    cur.execute("UPDATE payments SET status='paid',paid_at=UTC_TIMESTAMP() WHERE order_id=%s",(oid,))
            cur.execute("UPDATE orders SET status=%s,completed_at=IF(%s='completed',UTC_TIMESTAMP(),NULL) WHERE id=%s",
                        (data.status,data.status,oid))
            cur.execute("INSERT INTO order_status_history(order_id,actor_id,status) VALUES(%s,%s,%s)",(oid,user["id"],data.status))
        else:
            raise HTTPException(409,"Không thể chuyển đơn hàng sang trạng thái đã chọn.")
    return {"message":"Đã cập nhật đơn hàng."}


@router.get("/reports")
def reports(request: Request,start: date,end: date,period: Literal["day","month","year"]="day"):
    if end<start or start.year<1001 or end.year>=9999:
        raise HTTPException(422,"Khoảng thời gian chưa hợp lệ.")
    # completed_at is written in UTC. Report boundaries and labels use Vietnam time.
    bounds = (datetime.combine(start,datetime.min.time())-timedelta(hours=7),
              datetime.combine(end+timedelta(days=1),datetime.min.time())-timedelta(hours=7))
    fmt = {"day":"%Y-%m-%d","month":"%Y-%m","year":"%Y"}[period]
    with transaction() as cur:
        identity(cur,request,admin=True)
        cur.execute("SELECT COUNT(*) AS n FROM products")
        count = cur.fetchone()["n"]
        cur.execute("SELECT status,COUNT(*) AS n FROM orders GROUP BY status")
        statuses = cur.fetchall()
        cur.execute("SELECT DATE_FORMAT(completed_at+INTERVAL 7 HOUR,%s) AS period,SUM(total) AS revenue "
                    "FROM orders WHERE status='completed' AND completed_at >= %s AND completed_at < %s GROUP BY 1 ORDER BY 1",
                    (fmt,*bounds))
        revenue = cur.fetchall()
        cur.execute("SELECT v.product_id,p.name,SUM(i.quantity) AS quantity FROM order_items i "
                    "JOIN orders o ON o.id=i.order_id JOIN product_variants v ON v.id=i.variant_id "
                    "JOIN products p ON p.id=v.product_id WHERE o.status='completed' AND o.completed_at >= %s "
                    "AND o.completed_at < %s GROUP BY v.product_id,p.name ORDER BY quantity DESC,v.product_id LIMIT 10",bounds)
        return {"products":count,"orders":sum(r["n"] for r in statuses),"statuses":statuses,
                "revenue":revenue,"top_products":cur.fetchall()}
