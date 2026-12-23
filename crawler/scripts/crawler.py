import json
import argparse
from contextlib import nullcontext
from pathlib import Path
from tempfile import NamedTemporaryFile
from playwright.sync_api import sync_playwright
from urllib.parse import urljoin
if __package__:
    from .data_guard import backup, writer
else:
    from data_guard import backup, writer

URL = "https://tiki.vn/thoi-trang-nu/c931"
DOMAIN = "https://tiki.vn/"
RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"
RAW_DATA = RAW_DIR / "data.json"
CRAWLED_LINKS_FILE = RAW_DIR / "crawled_links.txt"


def save_menu(menu):
    with NamedTemporaryFile(mode="w", dir=RAW_DIR, suffix=".tmp", encoding="utf-8", delete=False) as output:
        temp = Path(output.name)
        try:
            json.dump(menu, output, ensure_ascii=False, indent=4)
            output.close()
            temp.replace(RAW_DATA)
        finally:
            output.close()
            temp.unlink(missing_ok=True)

def get_info_product(page): 
    product = {
        'Link sản phẩm': 'N/A',
        'Phân loại danh mục': [],
        'Tên sản phẩm': 'N/A',
        'Giá sản phẩm': 'N/A',
        'Bảng màu': [],
        'Bảng size': [],
        'Thông tin chi tiết': {},
        'Mô tả sản phẩm': []
    }
    try:
        #Lấy tên sản phẩm
        name = page.locator('h1').inner_text()
        product['Tên sản phẩm'] = name
        
        #Lấy giá sản phẩm
        price = page.locator('div.product-price__current-price').inner_text()
        product['Giá sản phẩm'] = price
        
        # Lấy bảng màu sản phẩm
        color_section = page.locator('div.sc-a7225a84-2.bMDykB').nth(0)
        colors = color_section.locator('span').all_inner_texts()
        product['Bảng màu'] = list(dict.fromkeys(c.strip() for c in colors if c.strip()))
        
        # Lấy bảng size
        size_section = page.locator('div.sc-a7225a84-2.bMDykB').nth(1)
        sizes = size_section.locator('span').all_inner_texts()
        product['Bảng size'] = [s.strip() for s in sizes if s.strip()]
        
        # Lấy thông tin chi tiết
        detail_info = page.get_by_text('Thông tin chi tiết', exact=True)
        for _ in range(15):
            if detail_info.count() > 0:
                break
            page.mouse.wheel(0, 800)
            page.wait_for_timeout(600)
        title = detail_info.first
        title.wait_for(timeout=15000)
        title.scroll_into_view_if_needed()
        page.wait_for_timeout(1000)
        container = title.locator('xpath=..')   
        raw = container.inner_text()
        lines = [l.strip() for l in raw.split('\n') if l.strip()]
        lines = lines[1:]
        product['Thông tin chi tiết'] = {lines[i]: lines[i + 1] for i in range(0, len(lines) - 1, 2)}
        
        # Lấy mô tả sản phẩm
        desc_title = page.get_by_text('Mô tả sản phẩm', exact=True)
        for _ in range(15):
            if desc_title.count() > 0:
                break
            page.mouse.wheel(0, 800)
            page.wait_for_timeout(600)
        desc_container = desc_title.locator('xpath=..')
        btn_more = desc_container.get_by_text('Xem thêm', exact=True)
        if btn_more.count() > 0:
            btn_more.first.click()
            page.wait_for_timeout(1000)
        desc_title = desc_title.first
        desc_title.wait_for(timeout=15000)
        desc_title.scroll_into_view_if_needed()
        page.wait_for_timeout(1000)
        raw_desc = desc_container.inner_text()
        lines = [l.strip() for l in raw_desc.split('\n') if l.strip()]
        lines = [l for l in lines[1:] if l not in ('Xem thêm', 'Thu gọn')]
        product['Mô tả sản phẩm'] = lines
    except Exception as e:
        print(f'Lỗi ở: {e}')
    return product

def get_full_menu(page):
    menu = []
    try:
        print('Danh sách menu cấp 1')
        page.wait_for_timeout(3000) # Đợi menu kịp render
        menu_lv1_section = page.locator('div.sc-d1be8d65-0.bFGLIR div.sc-36d678cb-1.jZopbL').all()
        for item in menu_lv1_section:
            section_link = item.locator('div.sc-36d678cb-2.bLoXGk a')
            link_lv1 = section_link.get_attribute('href')
            name_menu_lv1 = section_link.locator('div.sc-36d678cb-3.fZuZht').inner_text()
            menu.append({
                'Link danh mục lv1': urljoin(DOMAIN, link_lv1),
                'Tên danh mục lv1': name_menu_lv1,
                'Danh mục cấp 2': []
        })
        print('Đã hoàn thành thu thập thông tin menu cấp 1')

    # Lấy danh mục cấp 2
        print('Danh sách menu cấp 2')
        for item_lv1 in menu:
            menu_lv2 = []
            link_lv1 = item_lv1.get('Link danh mục lv1')
            page.goto(link_lv1, wait_until='domcontentloaded')
            page.wait_for_timeout(3000) # Đợi menu cấp 2 kịp render
            menu_lv2_section = page.locator('div.sc-36d678cb-1.jZopbL').all()
            print(f'Số danh mục tìm thấy trong {link_lv1} là: {len(menu_lv2_section)}')
            for item in menu_lv2_section:
                section_link = item.locator('a').first
                link_lv2 = section_link.get_attribute('href')
                name_menu_lv2 = section_link.locator('div.sc-36d678cb-3.fZuZht').inner_text()
                menu_lv2.append({
                    'Link danh mục lv2': urljoin(DOMAIN, link_lv2),
                    'Tên danh mục lv2': name_menu_lv2
                })
            item_lv1['Danh mục cấp 2'] = menu_lv2
        print('Đã hoàn thành thu thập thông tin menu cấp 2')
        
    # Lấy danh mục cấp 3 (nếu có)
        print('Danh sách menu cấp 3')
        for item_lv1 in menu:
            for item_lv2 in item_lv1['Danh mục cấp 2']:
                link_lv2 = item_lv2.get('Link danh mục lv2')
                try:
                    page.goto(link_lv2, wait_until='domcontentloaded')
                    page.wait_for_timeout(3000) # Đợi menu cấp 3 kịp render
                    menu_lv3_section = page.locator('div.sc-36d678cb-1.jZopbL').all()
                    print(f'Số danh mục tìm thấy trong {link_lv1} là: {len(menu_lv3_section)}')
                    if len(menu_lv3_section) == 0:
                        continue
                    menu_lv3 = []
                    for item_lv3 in menu_lv3_section:
                        section_link = item_lv3.locator('a').first
                        link_lv3 = section_link.get_attribute('href')
                        name_link_lv3 = section_link.locator('div.sc-36d678cb-3.fZuZht').inner_text()
                        menu_lv3.append({
                            'Link danh mục lv3': urljoin(DOMAIN, link_lv3),
                            'Tên danh mục lv3': name_link_lv3
                        })
                    if menu_lv3:
                        item_lv2['Danh mục cấp 3'] = menu_lv3
                except:
                    pass
        print('Đã hoàn thành thu thập thông tin menu cấp 3')
    except Exception as e:
        print(f'Error: {e}')
    return menu

def click_view_more_button(page):
    try:
        while True:
            btn_more = page.locator('div.sc-96e3ec6c-0.exZLJX div.sc-96e3ec6c-1.FZHyb').first
            if btn_more.count() == 0 or not btn_more.is_visible():
                print('Không còn nút Xem thêm nào khác')
                break       
            try:
                btn_more.scroll_into_view_if_needed()
                btn_more.click()
                page.wait_for_timeout(2000) 
            except Exception as e:
                print(f'Không thể click tiếp: {e}')
                break
    except Exception as e:
        print(f'Error: {e}')

def get_all_link_product(page):
    links = []
    try:
        all_links = page.locator('a.sc-68e86366-2.bPchof.product-item').all()
        for item in all_links:
            link_product = item.get_attribute('href')
            links.append(link_product)
        return links
    except Exception as e:
        print(f'Lỗi: {e}')
        return links

def main(apply=False):
    menu_data = json.loads(RAW_DATA.read_text(encoding="utf-8")) if RAW_DATA.exists() else []
    # JSON is authoritative when a previous run stopped between the two writes.
    crawled_links = {p["Link sản phẩm"] for parent in menu_data for child in parent.get("Danh mục cấp 2", [])
                     for group in [child, *child.get("Danh mục cấp 3", [])]
                     for p in group.get("Danh sách sản phẩm", []) if p.get("Link sản phẩm")}
    print(f"{RAW_DATA}: {len(crawled_links)} URL đã lưu.")
    if not apply:
        return
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    backup(RAW_DATA)
    backup(CRAWLED_LINKS_FILE)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=False)
        page = browser.new_page()
        page.goto(URL, wait_until='domcontentloaded', timeout=60000)

        print('===== BẮT ĐẦU QUÁ TRÌNH THU THẬP DỮ LIỆU =====')
        
        if not menu_data:
            print(f'Bắt đầu thu thập danh sách menu thời trang nữ')
            menu = get_full_menu(page)
        else:
            print('Sử dụng dữ liệu menu đã lấy trước đó từ data.json')
            menu = menu_data

        print(f'\nBắt đầu thu thập dữ liệu')
        for item_lv1 in menu:
            for item_lv2 in item_lv1.get('Danh mục cấp 2', []):
                danh_sach_can_cao = item_lv2.get('Danh mục cấp 3', [item_lv2])
                for dm in danh_sach_can_cao:
                    link_dm = dm.get('Link danh mục lv3') or dm.get('Link danh mục lv2')
                    if not link_dm:
                        continue
                        
                    page.goto(link_dm, wait_until='domcontentloaded', timeout=60000)
                    page.wait_for_timeout(3000) 
                    
                    click_view_more_button(page)
                    links = get_all_link_product(page)
                    
                    if 'Danh sách sản phẩm' not in dm:
                        dm['Danh sách sản phẩm'] = []                   
                    for link_sp in links:
                        full_link_sp = urljoin(DOMAIN, link_sp)
                        if full_link_sp in crawled_links:
                            continue

                        page.goto(full_link_sp, wait_until='domcontentloaded', timeout=60000)
                        page.wait_for_timeout(3000) 

                        info = get_info_product(page)
                        if info['Tên sản phẩm'] == 'N/A' or info['Giá sản phẩm'] == 'N/A':
                            continue

                        info['Link sản phẩm'] = full_link_sp
                        info['Phân loại danh mục'] = [
                            item_lv1.get('Tên danh mục lv1', ''),
                            item_lv2.get('Tên danh mục lv2', ''),
                            dm.get('Tên danh mục lv3', '')
                        ]
                        
                        dm['Danh sách sản phẩm'].append(info)
                        print(f"Đã cào: {info['Tên sản phẩm']}")

                        save_menu(menu)
                        with open(CRAWLED_LINKS_FILE, 'a', encoding='utf-8') as f:
                            f.write(full_link_sp + '\n')
                        crawled_links.add(full_link_sp)


        print("\nHoàn tất quá trình cào dữ liệu!")
        browser.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="Thu thập và lưu sau khi kiểm tra đường dẫn")
    apply = parser.parse_args().apply
    with writer(RAW_DATA) if apply else nullcontext():
        main(apply)
