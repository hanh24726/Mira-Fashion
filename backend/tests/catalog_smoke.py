"""Read-only browser acceptance test for the local catalog. Starts temporary HTTP servers."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from contextlib import ExitStack
from urllib.parse import urlencode, urlparse, parse_qs
from urllib.request import urlopen

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[2]
WEB = "http://127.0.0.1:8000"
API = "http://127.0.0.1:8000"


def get(path, **params):
    with urlopen(API + path + "?" + urlencode(params), timeout=12) as response:
        return json.load(response)


def server(stack, port, args):
    with socket.socket() as sock:
        if sock.connect_ex(("127.0.0.1", port)) == 0:
            if port == 8000:
                spec = get("/openapi.json")
                if spec["info"]["title"] == "Clothes Store API" and "/api/categories" in spec["paths"]:
                    return
            raise RuntimeError(f"Cổng {port} thuộc ứng dụng khác.")
    proc = subprocess.Popen([sys.executable, "-B", "-m", *args], cwd=ROOT,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    def stop():
        proc.terminate()
        proc.wait(timeout=10)
    stack.callback(stop)
    for _ in range(80):
        if proc.poll() is not None:
            raise RuntimeError(f"Không khởi động được server trên cổng {port}")
        with socket.socket() as sock:
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(.1)
    raise TimeoutError(port)


def descendants(node):
    yield node
    for child in node["children"]:
        yield from descendants(child)


def run():
    with ExitStack() as stack:
        server(stack, 8000, ["uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8000"])
        assert get("/")["message"]
        roots = get("/api/categories")
        assert len(roots) == 7
        by_id = {n["id"]: n for root in roots for n in descendants(root)}
        first = get("/api/products")
        assert first["limit"] == 12 and first["page"] == 1 and first["total_pages"] > 1
        item = first["products"][0]
        assert get(f"/api/products/{item['id']}")["id"] == item["id"]
        print("API GET OK. Roots:", len(roots), "Products:", first["total"])
        pw = stack.enter_context(sync_playwright())
        executable = os.getenv("CATALOG_BROWSER")
        if not executable:
            edge = Path(os.getenv("ProgramFiles(x86)", "")) / "Microsoft/Edge/Application/msedge.exe"
            executable = str(edge) if edge.is_file() else None
        browser = pw.chromium.launch(executable_path=executable, headless=True)
        stack.callback(browser.close)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto(WEB + "/index.html", wait_until="domcontentloaded")
        expect(page.locator("#departments a")).to_have_count(len(roots))
        expect(page.locator(".card")).to_have_count(8)
        assert page.locator(".hero").count() == 0
        expect(page.locator("#departments .department-card")).to_have_count(len(roots))
        expect(page.locator(".sidebar")).to_have_attribute("open", "")
        branch = next(n for n in roots if n["children"])
        li = page.locator(".menu-panel > ul > li").filter(has=page.get_by_role("link", name=branch["name"], exact=True)).first
        toggle = li.locator(":scope > button")
        toggle.click()
        expect(toggle).to_have_attribute("aria-expanded", "true")
        node = branch
        while node["children"]:
            node = node["children"][0]
            li = li.locator(":scope > ul > li").first
            if node["children"]:
                li.locator(":scope > button").click()
        expect(li.locator(":scope > button")).to_have_count(0)
        li.locator(":scope > a").click()
        expect(page.locator("#title")).to_have_text(node["name"])
        expect(page.locator("#crumbs")).to_contain_text(branch["name"])
        for cat in [branch, branch["children"][0], node]:
            subset = get("/api/products", category_id=cat["id"])
            assert subset["total"] and all(p["category_id"] in {n["id"] for n in descendants(cat)} for p in subset["products"])
        for slug in ("dam_nu", "chan_vay", "quan_nu", "ao_vest", "ao_kieu", "ao_crop", "ao_thun"):
            page.goto(f"{WEB}/pages/{slug}.html?sort=price_asc", wait_until="domcontentloaded")
            page.wait_for_url("**/products.html?**", wait_until="domcontentloaded")
            query = parse_qs(urlparse(page.url).query)
            group = by_id[int(query["category_id"][0])]
            assert group in roots and query["sort"] == ["price_asc"]
            expect(page.locator("#title")).to_have_text(group["name"])
            expect(page.locator(".card").first).to_be_visible()
        page.goto(WEB + "/pages/products.html", wait_until="domcontentloaded")
        page.locator(".pagination a").last.click()
        expect(page.locator(".pagination")).to_contain_text("Trang 2")
        form = page.locator("#filters")
        term = item["name"].split()[0]
        form.locator("[name=search]").fill(term)
        form.locator("[name=min_price]").fill(str(item["price"]))
        form.locator("[name=max_price]").fill(str(item["price"]))
        form.locator("[name=sort]").select_option("price_asc")
        form.locator("button").click()
        expect(page.locator(".card").first).to_be_visible()
        query = parse_qs(urlparse(page.url).query)
        assert "page" not in query and query["sort"] == ["price_asc"]
        expected = get("/api/products", search=term, min_price=item["price"], max_price=item["price"], sort="price_asc")
        assert all(p["price"] == item["price"] for p in expected["products"])
        expect(page.locator(".card h3")).to_have_text([p["name"] for p in expected["products"]])
        detail = expected["products"][0]
        page.route("**/*", lambda r: r.abort() if r.request.resource_type == "image" else r.continue_())
        page.locator(".card").first.click()
        expect(page.locator("#detail h1")).to_have_text(detail["name"])
        assert parse_qs(urlparse(page.url).query)["id"] == [str(detail["id"])]
        expect(page.locator("#detail .placeholder")).to_be_visible()
        expect(page.locator("#crumbs")).to_contain_text(by_id[detail["category_id"]]["name"])
        page.set_viewport_size({"width": 375, "height": 812})
        for path, ready in [("/index.html", "#departments a"), ("/pages/products.html", ".card"), (f"/pages/product-detail.html?id={item['id']}", "#detail h1")]:
            page.goto(WEB + path, wait_until="domcontentloaded")
            expect(page.locator(ready).first).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.goto(WEB + "/pages/products.html?search=__catalog_smoke_no_such_product_78123__", wait_until="domcontentloaded")
        expect(page.locator("#results")).to_contain_text("Không tìm thấy")
        page.route("**/api/products?**", lambda r: r.abort())
        page.reload(wait_until="domcontentloaded")
        expect(page.locator("#results")).to_contain_text("Chưa kết nối")
        assert not errors, errors
        print("Desktop/mobile OK. Category tree, seven legacy URLs, filters, pagination, detail, image fallback, empty/error states.")


if __name__ == "__main__":
    run()
