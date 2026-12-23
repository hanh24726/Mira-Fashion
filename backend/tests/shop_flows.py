"""HTTP integration scenarios. Caller must provide a newly created isolated schema."""
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.database import get_connection


def flows():
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT DATABASE()")
        if not cur.fetchone()[0].startswith("clothes_test_"):
            raise RuntimeError("Test fixtures require an isolated database.")
        cur.execute("INSERT INTO categories(name,path) VALUES('Gốc test','Gốc test')")
        root = cur.lastrowid
        conn.commit()
    headers = {"X-Store-Request":"1", "Origin":"http://127.0.0.1:5500"}
    with TestClient(app,headers=headers) as admin, TestClient(app,headers=headers) as buyer, TestClient(app,headers=headers) as visitor:
        def create_user(client,email):
            password = uuid4().hex
            data = {"email":email,"password":password}
            assert client.post("/api/auth/register",json={**data,"name":"Kiểm thử","confirm_password":password}).status_code==201
            assert client.post("/api/auth/login",json=data).status_code==200
            return data
        admin_creds = create_user(admin,"operator@example.org")
        buyer_creds = create_user(buyer,"buyer@example.org")
        create_user(visitor,"other@example.org")
        with get_connection() as conn, conn.cursor() as cur:
            cur.execute("UPDATE accounts SET role='admin' WHERE email=%s",(admin_creds["email"],))
            conn.commit()
        def call(client,method,path,status=200,**kw):
            response=client.request(method,"/api/"+path,**kw)
            assert response.status_code==status,(method,path,response.status_code,response.text[:300])
            return response.json()
        def add_category(name,parent):
            return call(admin,"POST","admin/categories",201,json={"name":name,"parent_id":parent})["id"]
        child=add_category("Nhánh",root)
        leaf=add_category("Lá",child)
        call(admin,"PATCH",f"admin/categories/{child}",409,json={"name":"Nhánh","parent_id":leaf})
        call(admin,"PATCH",f"admin/categories/{child}",json={"name":"Danh mục thử","parent_id":root})
        tree=call(visitor,"GET","categories")
        assert tree[0]["children"][0]["children"][0]["path"].endswith("Danh mục thử / Lá")
        p={"name":"Sản phẩm kiểm thử","category_id":leaf,"price":100000,"brand":"","colors":["Kem"],"sizes":["S","M"],"active":True}
        pid=call(admin,"POST","admin/products",201,json=p)["id"]
        def stock(size,n):
            call(admin,"POST",f"admin/products/{pid}/stock",json={"color":"Kem","size":size,"stock":n})
        stock("S",8); stock("M",1)
        def variants():
            return call(visitor,"GET",f"products/{pid}/availability")["variants"]
        small,medium=variants()
        cart="cart/items"
        add={"variant_id":small["variant_id"],"quantity":2}
        call(buyer,"POST",cart,json=add)
        call(buyer,"POST",cart,json={"variant_id":medium["variant_id"],"quantity":1})
        assert len(call(buyer,"GET","cart")["items"])==2
        call(buyer,"DELETE",cart+"/"+str(medium["variant_id"]))
        call(buyer,"PATCH",cart+"/"+str(small["variant_id"]),json={"quantity":3})
        call(buyer,"PATCH",cart+"/"+str(small["variant_id"]),409,json={"quantity":9})
        call(visitor,"GET","admin/orders",403)
        order={"name":"Khách thử","phone":"0900000000","address":"Địa chỉ thử","request_key":uuid4().hex,"promotion":"TEST10"}
        call(buyer,"POST","orders",409,json=order)
        assert variants()[0]["stock"]==8
        promo={"code":"TEST10","kind":"percent","amount":10,"minimum":100000,"starts_at":"2020-01-01T00:00:00Z",
               "ends_at":"2099-01-01T00:00:00Z","usage_limit":2,"active":True}
        promo_id=call(admin,"POST","admin/promotions",201,json=promo)["id"]
        call(admin,"PATCH",f"admin/promotions/{promo_id}",json=promo)
        assert call(buyer,"GET","promotions")[0]["claimed_count"] == 0
        call(buyer,"POST",f"promotions/{promo_id}/claim",201)
        call(buyer,"POST",f"promotions/{promo_id}/claim",409)
        assert call(admin,"GET","admin/promotions")[0]["claimed_count"] == 1
        race_id=call(admin,"POST","admin/promotions",201,json={**promo,"code":"RACE1","usage_limit":1})["id"]
        claim_barrier=Barrier(2)
        def race_claim(client):
            claim_barrier.wait(timeout=10)
            return client.post(f"/api/promotions/{race_id}/claim")
        with ThreadPoolExecutor(max_workers=2) as pool:
            claim_results=list(pool.map(race_claim,[buyer,visitor]))
        assert sorted(r.status_code for r in claim_results)==[201,201], [r.status_code for r in claim_results]
        assert next(r for r in call(admin,"GET","admin/promotions") if r["id"]==race_id)["claimed_count"]==2
        call(admin,"PATCH",f"admin/products/{pid}",json={**p,"active":False})
        call(buyer,"POST","orders",409,json=order)
        call(admin,"PATCH",f"admin/products/{pid}",json=p)
        placed=call(buyer,"POST","orders",json=order)
        oid=placed["id"]
        assert int(placed["total"])==270000 and placed["payment_status"]=="unpaid"
        assert next(r for r in call(buyer,"GET","promotions") if r["id"]==promo_id)["saved"] == 1
        assert call(buyer,"POST","orders",json=order)["id"]==oid
        call(visitor,"GET",f"orders/{oid}",404)
        call(buyer,"POST",f"products/{pid}/reviews",403,json={"order_item_id":placed["items"][0]["id"],"rating":5})
        call(admin,"PATCH",f"admin/orders/{oid}",json={"status":"approved"})
        call(buyer,"POST",f"orders/{oid}/cancel",json={})
        assert next(r for r in call(buyer,"GET","promotions") if r["id"]==promo_id)["used"] == 0
        assert variants()[0]["stock"]==8
        call(buyer,"POST",cart,json=add)
        order["request_key"]=uuid4().hex
        order2=call(buyer,"POST","orders",json=order)
        oid=order2["id"]
        call(visitor,"POST",cart,json={**add,"quantity":1})
        call(visitor,"POST","orders",409,json={**order,"request_key":uuid4().hex})
        for status in ("approved","shipping"):
            call(admin,"PATCH",f"admin/orders/{oid}",json={"status":status})
        call(buyer,"POST",f"orders/{oid}/cancel",409,json={"reason":"Quá muộn"})
        call(admin,"PATCH",f"admin/orders/{oid}",409,json={"status":"completed"})
        call(admin,"PATCH",f"admin/orders/{oid}",json={"status":"completed","cash_received":True})
        complete=call(buyer,"GET",f"orders/{oid}")
        assert complete["payment_status"]=="paid" and len(complete["history"])==4
        review_item=complete["items"][0]["id"]
        call(buyer,"POST",f"products/{pid}/reviews",201,json={"order_item_id":review_item,"rating":4,"comment":"Kiểm thử"})
        call(buyer,"POST",f"products/{pid}/reviews",409,json={"order_item_id":review_item,"rating":4})
        assert int(call(buyer,"GET",f"products/{pid}/reviews/summary")["count"]) == 1
        for period in ("day","month","year"):
            report=call(admin,"GET","admin/reports",params={"start":"2020-01-01","end":"2099-01-01","period":period})
            assert sum(int(r["revenue"]) for r in report["revenue"])==180000
            assert int(report["top_products"][0]["quantity"])==2 and report["orders"]==2
        assert len(call(admin,"GET","admin/orders?status=completed"))==1
        # A saved voucher can be used on another order, and that purchase grants a new review.
        call(buyer,"POST",cart,json={"variant_id":small["variant_id"],"quantity":1})
        repeated=call(buyer,"POST","orders",json={**order,"request_key":uuid4().hex})
        assert int(repeated["discount"]) == 10000
        for next_status in ("approved","shipping"):
            call(admin,"PATCH",f"admin/orders/{repeated['id']}",json={"status":next_status})
        call(admin,"PATCH",f"admin/orders/{repeated['id']}",json={"status":"completed","cash_received":True})
        repeated_item=call(buyer,"GET",f"orders/{repeated['id']}")["items"][0]["id"]
        call(buyer,"POST",f"products/{pid}/reviews",201,json={"order_item_id":repeated_item,"rating":5})
        assert int(call(buyer,"GET",f"products/{pid}/reviews/summary")["count"]) == 2
        assert next(r for r in call(buyer,"GET","promotions") if r["id"]==promo_id)["used_count"] == 2
        call(buyer,"POST",cart,json={"variant_id":small["variant_id"],"quantity":1})
        call(buyer,"POST","orders",409,json={**order,"request_key":uuid4().hex})
        # Two buyers compete for the last unit. The unsuccessful cart is preserved.
        def compete(client):
            barrier.wait(timeout=10)
            return client.post("/api/orders",json={**order,"request_key":uuid4().hex,"promotion":""})
        for _ in range(8):
            stock("S", 1)
            for client in (buyer,visitor):
                call(client,"DELETE",cart+"/"+str(small["variant_id"]))
                call(client,"POST",cart,json={**add,"quantity":1})
            barrier = Barrier(2)
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(compete,[visitor,buyer]))
            assert sorted(r.status_code for r in results)==[200,409], [r.status_code for r in results]
            assert variants()[0]["stock"] == 0
            winner = next(r for r in results if r.status_code==200)
            loser = next(r for r in results if r.status_code==409)
            assert "không đủ" in loser.json()["detail"], loser.json()
            call(admin,"PATCH",f"admin/orders/{winner.json()['id']}",json={"status":"cancelled","reason":"Kết thúc kiểm thử đồng thời"})
            assert variants()[0]["stock"] == 1
        call(buyer,"DELETE",cart+"/"+str(small["variant_id"]))
        stock("S", 4)
        call(buyer,"POST",cart,json={"variant_id":small["variant_id"],"quantity":1})
        call(buyer,"POST",cart,json={"variant_id":medium["variant_id"],"quantity":1})
        partial={**order,"promotion":"","request_key":uuid4().hex,"variant_ids":[medium["variant_id"]]}
        call(buyer,"POST","orders",409,json={**partial,"variant_ids":[99999999]})
        selected_order=call(buyer,"POST","orders",json=partial)
        assert len(selected_order["items"])==1 and selected_order["items"][0]["variant_id"]==medium["variant_id"]
        remaining=call(buyer,"GET","cart")["items"]
        assert len(remaining)==1 and remaining[0]["variant_id"]==small["variant_id"]
        call(buyer,"POST",f"orders/{selected_order['id']}/cancel",json={})
        return admin_creds,buyer_creds,pid
