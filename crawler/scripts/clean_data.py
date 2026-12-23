"""Lọc dữ liệu Tiki, chỉ xuất products_cleaned.json.

Nhấn Run trong VS Code hoặc truyền --input / --output.
Tìm data.json hoặc data trong crawler/data/raw.
"""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from contextlib import nullcontext
from tempfile import NamedTemporaryFile
if __package__:
    from .data_guard import backup, writer
else:
    from data_guard import backup, writer
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

# Danh mục được phép (chỉ lấy từ nhánh có tên thực sự tương ứng trong JSON).
CATEGORIES = {
    "Đầm nữ": ["Đầm dáng xòe", "Đầm dáng ôm", "Đầm suông", "Đầm công sở", "Đầm dự tiệc", "Đầm maxi", "Đầm Jumpsuit", "Đầm hai dây", "Đầm chữ A", "Đầm yếm", "Đầm Baby Doll"],
    "Chân váy": ["Chân váy dài", "Chân váy ngắn", "Chân váy xếp li", "Chân váy bút chì", "Chân váy chữ A"],
    "Quần nữ": ["Quần jean nữ", "Quần shorts nữ", "Quần tây nữ", "Quần baggy nữ", "Quần legging - tregging nữ", "Quần yếm"],
    "Áo vest - Áo khoác nữ": ["Áo cardigan nữ", "Áo vest, blazer nữ", "Áo len - Áo khoác nỉ nữ", "Áo khoác jeans nữ", "Áo khoác dạ nữ", "Áo khoác chống nắng nữ", "Áo khoác phao nữ", "Áo khoác da nữ", "Áo khoác bomber jackets", "Áo khoác gió nữ", "Áo hoodies nữ"],
    "Áo kiểu nữ": ["Áo kiểu nữ khác", "Áo ống"],
    "Áo crop-top": ["Áo crop-top tay dài", "Áo crop-top tay ngắn"],
    "Áo thun nữ": ["Áo hai dây - Áo ba lỗ nữ", "Áo thun nữ dài tay có cổ", "Áo thun nữ dài tay không cổ", "Áo thun nữ ngắn tay có cổ", "Áo thun nữ ngắn tay không cổ"],
}


def clean_text(value):
    if value is None:
        return ""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(value))).strip()


def key(value):
    text = clean_text(value).lower().replace("đ", "d")
    text = "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


CATEGORY_KEYS = {key(parent): (parent, {key(child): child for child in children}) for parent, children in CATEGORIES.items()}

# Một vài kiểu viết khác nhau trong dữ liệu nguồn.
SIZE_RE = re.compile(r"^(?:size\s*)?(?:free\s*size|freesize|one\s*size|xs|s|m|l|xl|xxl|xxxl|xxxxl|[2-9]xl|\d{2,3})(?:\s*\([^)]*\)\s*(?:kg)?)?$", re.I)


def looks_like_size(value):
    s = clean_text(value)
    return bool(SIZE_RE.fullmatch(s)) or s.lower() in {"1 size", "size tu do", "size tự do"}


def normalize_size(value):
    s = clean_text(value)
    m = re.match(r"^(?:size\s*)?(free\s*size|freesize|one\s*size|xs|s|m|l|xl|xxl|xxxl|xxxxl|[2-9]xl|\d{2,3})(.*)$", s, re.I)
    if not m:
        return s
    raw = m.group(1).replace(" ", "").upper()
    size = {"XXL": "2XL", "XXXL": "3XL", "XXXXL": "4XL", "FREESIZE": "Freesize", "ONESIZE": "Freesize"}.get(raw, raw)
    tail = clean_text(m.group(2))
    return size + (" " + tail if tail else "")


def normalize_color(value):
    s = clean_text(value)
    if s.lower().startswith("màu "):
        s = s[4:].strip()
    return s[:1].upper() + s[1:].lower() if s else ""


def dedupe(items):
    out, seen = [], set()
    for item in items:
        if not item:
            continue
        k = key(item)
        if k not in seen:
            seen.add(k)
            out.append(item)
    return out


def split_colors_sizes(prod):
    raw_colors = prod.get("Bảng màu") if isinstance(prod.get("Bảng màu"), list) else []
    raw_sizes = prod.get("Bảng size") if isinstance(prod.get("Bảng size"), list) else []
    colors, sizes = [], []
    for item in [*raw_colors, *raw_sizes]:
        s = clean_text(item)
        if not s:
            continue
        if looks_like_size(s):
            sizes.append(normalize_size(s))
        else:
            colors.append(normalize_color(s))
    colors, sizes = dedupe(colors), dedupe(sizes)
    return colors or ["1 màu"], sizes or ["1 size"]


def parse_price(value):
    raw = clean_text(value).replace("₫", "").replace("đ", "").replace("VND", "").replace("vnđ", "").replace(" ", "")
    if not re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+|\d+", raw):
        return None
    price = int(raw.replace(".", "").replace(",", ""))
    return price if price > 0 else None


def get_ids(url):
    url = clean_text(url)
    try:
        parts = urlsplit(url)
    except ValueError:
        return None, None
    if parts.scheme not in ("https", "http") or parts.hostname not in ("tiki.vn", "www.tiki.vn"):
        return None, None
    match = re.search(r"-p(\d+)\.html$", parts.path, re.I)
    if not match:
        return None, None
    spid = parse_qs(parts.query).get("spid", [None])[0]
    return match.group(1), spid if spid and spid.isdigit() else None


def extract_specs(specs):
    if not isinstance(specs, dict):
        return {"brand": ""}
    # Khôi phục những trường hợp cặp key/value bị xô lệch trong crawler.
    pairs = [(clean_text(k), clean_text(v)) for k, v in specs.items()]
    tokens = [token for pair in pairs for token in pair]
    targets = {"Thương hiệu": "brand"}
    result = {field: "" for field in targets.values()}
    for label, field in targets.items():
        if label in specs and clean_text(specs[label]) and clean_text(specs[label]) not in targets:
            result[field] = clean_text(specs[label])
        elif label in tokens:
            pos = tokens.index(label)
            if pos + 1 < len(tokens) and tokens[pos + 1] not in targets:
                result[field] = tokens[pos + 1]
    return result


def iter_products(root):
    """Duyệt sản phẩm cấp 2/cấp 3; không dựa vào tên trong từng product."""
    for cat1 in root:
        parent_key = key(cat1.get("Tên danh mục lv1"))
        if parent_key not in CATEGORY_KEYS:
            continue
        canonical_parent, allowed_children = CATEGORY_KEYS[parent_key]
        for cat2 in cat1.get("Danh mục cấp 2", []):
            child_key = key(cat2.get("Tên danh mục lv2"))
            if child_key not in allowed_children:
                continue
            canonical_child = allowed_children[child_key]
            for product in cat2.get("Danh sách sản phẩm", []):
                yield canonical_parent, canonical_child, "", product
            for cat3 in cat2.get("Danh mục cấp 3", []):
                child3 = clean_text(cat3.get("Tên danh mục lv3"))
                for product in cat3.get("Danh sách sản phẩm", []):
                    yield canonical_parent, canonical_child, child3, product


def main(input_path, output_dir, apply=False):
    with open(input_path, encoding="utf-8") as f:
        root = json.load(f)
    if not isinstance(root, list):
        raise ValueError("JSON gốc phải là danh sách danh mục cấp 1")

    records, rejected = [], []
    stats = Counter()
    for parent, child, grandchild, prod in iter_products(root):
        stats["selected_raw"] += 1
        if not isinstance(prod, dict):
            rejected.append({"category": parent, "subcategory": child, "name": "", "url": "", "reason": "not_dict"})
            continue
        name = clean_text(prod.get("Tên sản phẩm"))
        url = clean_text(prod.get("Link sản phẩm"))
        pid, spid = get_ids(url)
        price = parse_price(prod.get("Giá sản phẩm"))
        reasons = []
        if not pid:
            reasons.append("invalid_url")
        if not name or name.upper() == "N/A":
            reasons.append("missing_name")
        if price is None:
            reasons.append("invalid_price")
        if reasons:
            rejected.append({"category": parent, "subcategory": child, "name": name, "url": url, "reason": ";".join(reasons)})
            continue
        colors, sizes = split_colors_sizes(prod)
        specs = extract_specs(prod.get("Thông tin chi tiết"))
        records.append({
            "tiki_product_id": pid,
            "tiki_spid": spid,
            "category_lv1": parent,
            "category_lv2": child,
            "category_lv3": grandchild,
            "name": name,
            "price": price,
            "colors": colors,
            "sizes": sizes,
            "brand": specs["brand"],
            "source_url": url,
        })

    # Xóa TOÀN BỘ bản ghi thuộc các ID xuất hiện từ 2 lần trở lên.
    id_counts = Counter(item["tiki_product_id"] for item in records)
    duplicated_ids = {pid for pid, count in id_counts.items() if count > 1}
    masters = [item for item in records if item["tiki_product_id"] not in duplicated_ids]

    # Chỉ xuất một file dữ liệu sạch, không tạo CSV hoặc báo cáo phụ.
    cleaned_path = output_dir / "products_cleaned.json"
    old = json.loads(cleaned_path.read_text(encoding="utf-8")) if cleaned_path.is_file() else []
    prior = {str(item["tiki_product_id"]): item for item in old}
    if len(prior) != len(old):
        raise ValueError("Tệp sạch hiện tại có ID trùng. Cần đối chiếu trước khi ghi.")
    for item in masters:
        previous = prior.get(item["tiki_product_id"], {})
        if previous.get("images"):
            item["images"] = previous["images"]
    new_ids = {item["tiki_product_id"] for item in masters}
    removed = prior.keys() - new_ids
    print(f"Thêm {len(new_ids - prior.keys())} ID, bỏ {len(removed)} ID; "
          f"{sum(bool(prior[k].get('images')) for k in removed)} ID bị bỏ có ảnh.")
    print(f"Sản phẩm hợp lệ không trùng ID: {len(masters)}")
    print(f"Đã loại toàn bộ {len(duplicated_ids)} nhóm ID trùng "
          f"({len(records) - len(masters)} bản ghi).")
    print(f"Bản ghi không hợp lệ: {len(rejected)}")
    if not apply or old == masters:
        print("Không ghi tệp.")
        return
    output_dir.mkdir(parents=True, exist_ok=True)
    backup(cleaned_path)
    with NamedTemporaryFile(mode="w", dir=output_dir, encoding="utf-8", delete=False) as out:
        temp = Path(out.name)
        try:
            json.dump(masters, out, ensure_ascii=False, indent=2)
            out.close()
            temp.replace(cleaned_path)
        finally:
            out.close()
            temp.unlink(missing_ok=True)


def find_default_input():
    """Tự tìm file gốc theo cấu trúc project của người dùng."""
    crawler_dir = Path(__file__).resolve().parent.parent
    candidates = [
        crawler_dir / "data" / "raw" / "data.json",
        crawler_dir / "data" / "raw" / "data",
        crawler_dir / "data.json",
        crawler_dir / "data",
        Path(__file__).resolve().parent / "data.json",
        Path(__file__).resolve().parent / "data",
    ]
    for path in candidates:
        if path.is_file():
            return path
    paths = "\n".join(f"  - {p}" for p in candidates)
    raise FileNotFoundError(
        "Không tìm thấy file dữ liệu gốc. Đã kiểm tra:\n" + paths
        + "\nHãy đặt file tại crawler/data/raw/data.json "
        + "(hoặc crawler/data/raw/data), hoặc dùng --input DUONG_DAN."
    )


if __name__ == "__main__":
    crawler_dir = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(
        description="Lọc sản phẩm thời trang nữ, xóa toàn bộ ID xuất hiện nhiều lần."
    )
    parser.add_argument(
        "--input", type=Path, default=None,
        help="Đường dẫn tới JSON nguồn; nếu bỏ qua sẽ tự tìm data.json hoặc data."
    )
    parser.add_argument(
        "--output", type=Path,
        default=crawler_dir / "data" / "cleaned",
        help="Thư mục lưu JSON, CSV và báo cáo."
    )
    parser.add_argument("--apply", action="store_true", help="Sao lưu và ghi sau khi đối chiếu")
    args = parser.parse_args()
    input_path = args.input if args.input is not None else find_default_input()
    if not input_path.is_file():
        parser.error(f"Không tìm thấy file đầu vào: {input_path.resolve()}")
    print(f"Đang đọc: {input_path.resolve()}")
    print(f"Thư mục xuất: {args.output.resolve()}")
    with writer(args.output / "products_cleaned.json") if args.apply else nullcontext():
        main(input_path, args.output, args.apply)
