"""Import products_cleaned.json (with up to one image in `images`) into MySQL.

From E:\\Clothes_Store:
  & '.\\crawler\\env\\Scripts\\python.exe' -m pip install mysql-connector-python
  $env:MYSQL_PASSWORD = 'your_password'
  & '.\\crawler\\env\\Scripts\\python.exe' backend\\scripts\\import_products.py --check
  & '.\\crawler\\env\\Scripts\\python.exe' backend\\scripts\\import_products.py --apply

The --check mode validates the JSON without connecting to MySQL.
"""
import argparse
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
DATA_FILE = ROOT / "crawler" / "data" / "cleaned" / "products_cleaned.json"


def valid_http_url(value):
    if not isinstance(value, str) or not value.strip():
        return None
    value = value.strip()
    url = urlsplit(value)
    return value if url.scheme in ("http", "https") and url.hostname else None


def get_first_image(product):
    # The latest image crawler stores `images` as a list of URL strings.
    images = product.get("images", [])
    if isinstance(images, str):
        images = [images]
    if not isinstance(images, list):
        return None
    for image in images:
        if isinstance(image, dict):
            image = image.get("url") or image.get("image_url")
        url = valid_http_url(image)
        if url:
            return url
    return None


def load_and_validate(path):
    with path.open("r", encoding="utf-8") as f:
        products = json.load(f)
    if not isinstance(products, list):
        raise ValueError("products_cleaned.json phai la mang JSON.")
    seen = set()
    for i, p in enumerate(products, 1):
        if not isinstance(p, dict):
            raise ValueError(f"Dong {i} khong phai object.")
        pid = str(p.get("tiki_product_id") or "").strip()
        if not pid:
            raise ValueError(f"Dong {i}: thieu tiki_product_id")
        if pid in seen:
            raise ValueError(f"ID trung: {pid}; dung import de kiem tra")
        seen.add(pid)
        if not isinstance(p.get("name"), str) or not p["name"].strip():
            raise ValueError(f"Dong {i}: thieu ten")
        if not isinstance(p.get("price"), int) or p["price"] <= 0:
            raise ValueError(f"Dong {i}: gia khong hop le")
        if not p.get("category_lv1") or not p.get("category_lv2"):
            raise ValueError(f"Dong {i}: thieu danh muc")
        for key in ("colors", "sizes"):
            if not isinstance(p.get(key), list) or not p[key]:
                raise ValueError(f"Dong {i}: {key} phai la list khong rong")
    return products


def category_id(cursor, names, cache):
    parent_id = None
    path_parts = []
    for name in names:
        name = name.strip()
        if not name:
            continue
        path_parts.append(name)
        path = " / ".join(path_parts)
        if path in cache:
            parent_id = cache[path]
            continue
        cursor.execute("SELECT id FROM categories WHERE path=%s", (path,))
        row = cursor.fetchone()
        if row:
            parent_id = row[0]
        else:
            cursor.execute(
                "INSERT INTO categories(name, path, parent_id) VALUES (%s,%s,%s)",
                (name, path, parent_id),
            )
            parent_id = cursor.lastrowid
        cache[path] = parent_id
    if parent_id is None:
        raise ValueError("Khong the xac dinh danh muc")
    return parent_id


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Chi kiem tra JSON, khong ket noi MySQL (mac dinh)")
    mode.add_argument("--apply", action="store_true", help="Ghi MySQL sau khi da kiem tra va sao luu")
    args = parser.parse_args()
    if not DATA_FILE.is_file():
        sys.exit(f"Khong tim thay: {DATA_FILE}")
    products = load_and_validate(DATA_FILE)
    count_images = sum(bool(get_first_image(p)) for p in products)
    print(f"Hop le: {len(products)} san pham; co URL anh: {count_images}; chua co: {len(products)-count_images}")
    if not args.apply:
        return

    password = os.environ.get("MYSQL_PASSWORD")
    if password is None:
        sys.exit("Chua co MYSQL_PASSWORD. Chay: $env:MYSQL_PASSWORD = 'mat_khau_cua_ban'")

    import mysql.connector
    conn = mysql.connector.connect(
        host=os.environ.get("MYSQL_HOST", "127.0.0.1"),
        port=int(os.environ.get("MYSQL_PORT", "3306")),
        user=os.environ.get("MYSQL_USER", "root"),
        password=password,
        database=os.environ.get("MYSQL_DATABASE", "clothes_store"),
    )
    cursor = conn.cursor()
    cache = {}
    try:
        for p in products:
            category = category_id(cursor, [p.get("category_lv1", ""), p.get("category_lv2", ""), p.get("category_lv3", "")], cache)
            cursor.execute(
                """INSERT INTO products
                    (tiki_product_id,tiki_spid,category_id,name,price,brand,colors,sizes,image_url,source_url)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                   ON DUPLICATE KEY UPDATE
                     tiki_spid=VALUES(tiki_spid), category_id=VALUES(category_id),
                     name=VALUES(name), price=VALUES(price), brand=VALUES(brand),
                     colors=VALUES(colors), sizes=VALUES(sizes),
                     image_url=COALESCE(VALUES(image_url), products.image_url), source_url=VALUES(source_url)""",
                (
                    str(p["tiki_product_id"]), str(p["tiki_spid"]) if p.get("tiki_spid") else None,
                    category, p["name"].strip(), p["price"], p.get("brand") or None,
                    json.dumps(p["colors"], ensure_ascii=False),
                    json.dumps(p["sizes"], ensure_ascii=False),
                    get_first_image(p), valid_http_url(p.get("source_url")),
                ),
            )
        conn.commit()
        print(f"Import/Update hoan tat: {len(products)} san pham.")
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    main()
