import json
from contextlib import contextmanager
from ..database import get_connection

ALLOWED_SORTS = {
    "newest": "p.id DESC",
    "oldest": "p.id ASC",
    "price_asc": "p.price ASC, p.id ASC",
    "price_desc": "p.price DESC, p.id DESC",
    "name_asc": "p.name ASC, p.id ASC",
}


@contextmanager
def db_cursor():
    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        try:
            yield cursor
        finally:
            cursor.close()
    finally:
        conn.close()


def normalize_product(row):
    if row is None:
        return None
    row["price"] = int(row["price"])
    for field in ("colors", "sizes"):
        if isinstance(row.get(field), (bytes, bytearray)):
            row[field] = row[field].decode("utf-8")
        if isinstance(row.get(field), str):
            row[field] = json.loads(row[field])
    if row.get("created_at") is not None:
        row["created_at"] = row["created_at"].isoformat()
    if row.get("updated_at") is not None:
        row["updated_at"] = row["updated_at"].isoformat()
    if "review_average" in row:
        row["review_average"] = float(row["review_average"] or 0)
    return row


def list_products(page=1, limit=12, search=None, category_id=None,
                  min_price=None, max_price=None, sort="newest", size=None, color=None, brand=None):
    filters = []
    params = []
    if search:
        filters.append("p.name LIKE %s")
        params.append(f"%{search.strip()}%")
    if category_id is not None:
        # Include every descendant of the selected category.
        filters.append("""p.category_id IN (
            WITH RECURSIVE subtree AS (
                SELECT id FROM categories WHERE id = %s
                UNION ALL
                SELECT c.id FROM categories c
                JOIN subtree s ON c.parent_id = s.id
            ) SELECT id FROM subtree
        )""")
        params.append(category_id)
    if min_price is not None:
        filters.append("p.price >= %s")
        params.append(min_price)
    if max_price is not None:
        filters.append("p.price <= %s")
        params.append(max_price)
    if size:
        filters.append("JSON_CONTAINS(p.sizes,JSON_QUOTE(%s))")
        params.append(size)
    if color:
        filters.append("JSON_CONTAINS(p.colors,JSON_QUOTE(%s))")
        params.append(color)
    if brand:
        filters.append("p.brand = %s")
        params.append(brand)
    where_sql = " WHERE " + " AND ".join(filters) if filters else ""

    with db_cursor() as cursor:
        cursor.execute("SELECT COUNT(*) AS total FROM products p" + where_sql, tuple(params))
        total = cursor.fetchone()["total"]
        query = ("""SELECT p.id, p.tiki_product_id, p.category_id,
                p.name, p.price, p.brand, p.colors, p.sizes, p.image_url,
                COALESCE(r.review_count,0) AS review_count,COALESCE(r.review_average,0) AS review_average
                FROM products p LEFT JOIN (
                  SELECT product_id,COUNT(*) AS review_count,AVG(rating) AS review_average
                  FROM reviews GROUP BY product_id
                ) r ON r.product_id=p.id""" + where_sql +
                " ORDER BY " + ALLOWED_SORTS[sort] + " LIMIT %s OFFSET %s")
        cursor.execute(query, tuple(params + [limit, (page - 1) * limit]))
        rows = cursor.fetchall()
    return {
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": (total + limit - 1) // limit,
        "products": [normalize_product(row) for row in rows],
    }


def product_filter_options():
    with db_cursor() as cursor:
        cursor.execute("SELECT brand,colors,sizes FROM products")
        rows=cursor.fetchall()
    brands=set();colors=set();sizes=set()
    for row in rows:
        if row["brand"]:
            brands.add(row["brand"])
        for key,target in (("colors",colors),("sizes",sizes)):
            raw=row[key]
            if isinstance(raw,(bytes,bytearray)):
                raw=raw.decode("utf-8")
            if isinstance(raw,str):
                raw=json.loads(raw)
            target.update(str(value) for value in (raw or []) if value)
    return {"brands":sorted(brands),"colors":sorted(colors),"sizes":sorted(sizes)}


def get_product(product_id):
    with db_cursor() as cursor:
        cursor.execute("SELECT * FROM products WHERE id = %s", (product_id,))
        row = cursor.fetchone()
    return normalize_product(row)


def list_categories():
    with db_cursor() as cursor:
        cursor.execute("SELECT id, name, path, parent_id FROM categories ORDER BY id ASC")
        rows = cursor.fetchall()
    return rows
