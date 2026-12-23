"""Browser smoke test. Every business request goes to the isolated test API."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import socket
from urllib.request import urlopen
from playwright.sync_api import expect, sync_playwright
from .catalog_smoke import server


def test_browser(admin, buyer, pid):
    if not os.environ["MYSQL_DATABASE"].startswith("clothes_test_"):
        raise RuntimeError("Isolated schema required")
    with ExitStack() as stack:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port=sock.getsockname()[1]
        server(stack,port,["uvicorn","backend.app.main:app","--host","127.0.0.1","--port",str(port)])
        with urlopen(f"http://127.0.0.1:{port}/api/products?limit=1") as response:
            data=json.load(response)
            assert data["total"]==1 and data["products"][0]["id"]==pid
        web = f"http://127.0.0.1:{port}"
        pw=stack.enter_context(sync_playwright())
        edge=Path(os.getenv("ProgramFiles(x86)",""))/"Microsoft/Edge/Application/msedge.exe"
        browser=pw.chromium.launch(executable_path=os.getenv("CATALOG_BROWSER") or (str(edge) if edge.is_file() else None))
        stack.callback(browser.close)
        page=browser.new_page(viewport={"width":1280,"height":800})
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.route("http://127.0.0.1:8000/**",lambda r:r.abort())
        def login(creds, is_admin=False):
            page.goto(web+"/pages/account.html")
            page.get_by_role("link", name="Đăng ký ngay").click()
            expect(page.locator("#register")).to_be_visible()
            page.get_by_role("link", name="Đăng nhập").click()
            form=page.locator("#login")
            form.locator("[name=email]").fill(creds["email"])
            form.locator("[name=password]").fill(creds["password"])
            form.get_by_role("button",name="Đăng nhập").click()
            expect(page).to_have_url(web+("/admin/dashboard.html" if is_admin else "/pages/products.html"))
        login(buyer)
        page.goto(f"{web}/pages/product-detail.html?id={pid}")
        page.get_by_role("button",name="Thêm vào giỏ").click()
        page.get_by_role("link",name="Xem giỏ hàng").click()
        page.get_by_role("link",name="Mua hàng").click()
        f=page.locator("#checkout-form")
        f.locator("[name=name]").fill("Kiểm thử giao diện")
        f.locator("[name=phone]").fill("0900000000")
        f.locator("[name=address]").fill("Địa chỉ kiểm thử")
        page.get_by_role("button",name="Xác nhận đặt hàng").click()
        expect(page.locator("#order")).to_contain_text("Thanh toán khi nhận hàng")
        page.on("dialog",lambda d:d.accept("Đổi lựa chọn") if d.type=="prompt" else d.accept())
        page.get_by_role("button",name="Hủy đơn").click()
        expect(page.locator("#order")).to_contain_text("Đã hủy")
        page.goto(web+"/pages/account.html")
        page.locator("#logout").click()
        expect(page.locator("#login")).to_be_visible()
        login(admin,True)
        page.goto(web+"/admin/dashboard.html")
        expect(page.locator("#admin-nav a")).to_have_count(6)
        page.locator("#workspace").get_by_role("button",name="Thêm sản phẩm").click()
        expect(page.get_by_label("Giá (₫)")).to_be_visible()
        for view,title in [("categories","Danh mục sản phẩm"),("orders","Quản lý đơn hàng"),
                           ("promotions","Quản lý khuyến mãi"),("reports","Báo cáo doanh thu")]:
            page.goto(web+"/admin/dashboard.html?view="+view)
            expect(page.get_by_role("heading",name=title,level=1)).to_be_visible()
        page.goto(web+"/admin/accounts.html")
        expect(page.locator("#rows")).to_contain_text(buyer["email"])
        page.get_by_role("button",name="Đăng xuất").click()
        expect(page).to_have_url(web+"/admin/index.html")
        expect(page.locator("#admin-login")).to_be_visible()
        page.locator("#admin-login [name=email]").fill(admin["email"])
        page.locator("#admin-login [name=password]").fill(admin["password"])
        page.locator("#admin-login").get_by_role("button",name="Đăng nhập").click()
        expect(page).to_have_url(web+"/admin/dashboard.html")
        page.goto(web+"/pages/account.html")
        page.set_viewport_size({"width":375,"height":812})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors,errors
