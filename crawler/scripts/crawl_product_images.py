"""Chỉ lấy 1 URL ảnh đại diện cho mỗi sản phẩm vào products_cleaned.json.

Cài đặt:
    python -m pip install playwright
    python -m playwright install chromium

Chạy thử:
    python crawler/scripts/crawl_product_images.py --limit 10 --headed
Chạy tiếp:
    python crawler/scripts/crawl_product_images.py --limit 0

Chỉ thu thập từ trang có thể truy cập bình thường; không vượt CAPTCHA/chống bot.
Kiểm tra ảnh và quyền sử dụng trước khi hiển thị công khai.
"""

import argparse
import json
import os
import re
import time
from contextlib import nullcontext
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
if __package__:
    from .data_guard import backup, writer
else:
    from data_guard import backup, writer

CRAWLER_DIR = Path(__file__).resolve().parents[1]
DEFAULT_JSON = CRAWLER_DIR / 'data' / 'cleaned' / 'products_cleaned.json'


def is_product_image(url):
    if not isinstance(url, str) or not url.startswith(('https://', 'http://')):
        return False
    parsed = urlparse(url)
    host = (parsed.hostname or '').lower()
    if not (host.endswith('.tikicdn.com') or host == 'tikicdn.com'):
        return False
    path = parsed.path.lower()
    if re.search(r'\.(svg|gif)(?:$|\?)', path):
        return False
    return any(part in path for part in ('/product/', '/cache/', '/ts/'))


def add_urls(value, urls):
    if isinstance(value, str):
        if is_product_image(value) and value not in urls:
            urls.append(value)
    elif isinstance(value, list):
        for x in value:
            add_urls(x, urls)


def read_json(path):
    with path.open('r', encoding='utf-8') as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError('File JSON cần là danh sách sản phẩm (array).')
    return data


def save_atomic(path, data):
    temp = path.with_suffix(path.suffix + '.tmp')
    try:
        with temp.open('w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(temp, path)
    finally:
        if temp.exists():
            temp.unlink()


def extract_images(page):
    urls = []
    # Ảnh chính của sản phẩm thường xuất hiện trong metadata.
    for selector in ('meta[property="og:image"]', 'meta[name="twitter:image"]'):
        try:
            value = page.locator(selector).first.get_attribute('content', timeout=1500)
            add_urls(value, urls)
        except Exception:
            pass

    # Dữ liệu sản phẩm dạng JSON-LD, nếu trang cung cấp.
    try:
        scripts = page.locator('script[type="application/ld+json"]').all()
        for script in scripts[:10]:
            try:
                obj = json.loads(script.inner_text(timeout=1500))
            except Exception:
                continue
            nodes = obj if isinstance(obj, list) else [obj]
            for node in nodes:
                if not isinstance(node, dict):
                    continue
                nodes2 = node.get('@graph', [node])
                if not isinstance(nodes2, list):
                    nodes2 = [node]
                for item in nodes2:
                    if isinstance(item, dict) and 'Product' in str(item.get('@type', '')):
                        add_urls(item.get('image'), urls)
    except Exception:
        pass

    # URL hình đã hiển thị trong HTML, chỉ lấy ở gallery sản phẩm.
    try:
        gallery = page.locator(
            '[data-view-id*="pdp_main_view" ] img, '
            '[class*="Thumbnail"] img, '
            '[class*="thumbnail"] img, '
            '[class*="Gallery"] img, '
            '[class*="gallery"] img'
        )
        for element in gallery.all()[:30]:
            for attr in ('src', 'data-src', 'data-original'):
                add_urls(element.get_attribute(attr), urls)
    except Exception:
        pass
    return urls[:1]


def main(path, limit, headed, delay, timeout, check=False):
    if not path.is_file():
        raise FileNotFoundError(f'Không tìm thấy dữ liệu sạch: {path}')
    data = read_json(path)
    pending = [p for p in data if not p.get('images')]
    if limit > 0:
        pending = pending[:limit]
    print(f'Tổng sản phẩm: {len(data)} | Chưa có ảnh: {sum(not p.get("images") for p in data)}')
    print(f'Sẽ thử: {len(pending)} sản phẩm')
    if check or not pending:
        return
    backup(path)

    success = 0
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=not headed)
        page = browser.new_page(viewport={'width': 1280, 'height': 900})
        try:
            for i, product in enumerate(pending, 1):
                pid = product.get('tiki_product_id', '?')
                url = product.get('source_url', '')
                if not url.startswith('https://tiki.vn/'):
                    print(f'[{i}/{len(pending)}] {pid}: bỏ qua URL không hợp lệ')
                    continue
                try:
                    response = page.goto(url, wait_until='domcontentloaded', timeout=timeout)
                    if response and response.status >= 400:
                        print(f'[{i}/{len(pending)}] {pid}: HTTP {response.status}')
                        continue
                    page.wait_for_timeout(1000)
                    images = extract_images(page)
                    if images:
                        product['images'] = images
                        # Lưu sau từng sản phẩm thành công để có thể tiếp tục nếu gián đoạn.
                        save_atomic(path, data)
                        success += 1
                        print(f'[{i}/{len(pending)}] {pid}: đã lấy ảnh đại diện')
                    else:
                        print(f'[{i}/{len(pending)}] {pid}: không tìm thấy ảnh')
                except PlaywrightTimeoutError:
                    print(f'[{i}/{len(pending)}] {pid}: hết thời gian tải trang')
                except Exception as exc:
                    print(f'[{i}/{len(pending)}] {pid}: lỗi {type(exc).__name__}: {exc}')
                time.sleep(delay)
        finally:
            browser.close()

    print(f'Hoàn tất lượt chạy: {success}/{len(pending)} sản phẩm có ảnh mới.')
    print('Dữ liệu cập nhật:', path)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Chỉ lấy một ảnh đại diện vào products_cleaned.json')
    parser.add_argument('--input', type=Path, default=DEFAULT_JSON)
    parser.add_argument('--limit', type=int, default=10,
                        help='Số sản phẩm thử; 0 = tất cả sản phẩm chưa có ảnh')
    parser.add_argument('--headed', action='store_true', help='Hiện cửa sổ trình duyệt')
    parser.add_argument('--check', action='store_true', help='Chỉ đối chiếu, không mở trình duyệt hoặc ghi tệp')
    parser.add_argument('--delay', type=float, default=2.0, help='Giãn cách giữa các trang, giây')
    parser.add_argument('--timeout', type=int, default=25000, help='Timeout tải trang, mili giây')
    args = parser.parse_args()
    path = args.input.resolve()
    with nullcontext() if args.check else writer(path):
        main(path, args.limit, args.headed, args.delay, args.timeout, args.check)
