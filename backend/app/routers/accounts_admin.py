from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import StrictBool
from .auth import Payload
from ..services.accounts import identity, transaction

router = APIRouter(prefix="/api/admin/accounts", tags=["Admin accounts"])


class Status(Payload):
    locked: StrictBool


@router.get("")
def accounts(request: Request, search: str = Query("", max_length=254), page: int = Query(1, ge=1)):
    with transaction() as cur:
        identity(cur, request, admin=True)
        term = "%" + search.strip() + "%"
        clause = " FROM accounts WHERE role='customer' AND (email LIKE %s OR name LIKE %s OR phone LIKE %s)"
        cur.execute("SELECT COUNT(*) AS total" + clause, (term, term, term))
        total = cur.fetchone()["total"]
        cur.execute("SELECT id,email,name,phone,locked,created_at" + clause + " ORDER BY id LIMIT 30 OFFSET %s",
                    (term, term, term, (page - 1) * 30))
        return {"total": total, "page": page, "accounts": cur.fetchall()}


@router.get("/{account_id}")
def account_detail(account_id: int, request: Request):
    with transaction() as cur:
        identity(cur, request, admin=True)
        cur.execute("SELECT u.id,u.email,u.name,u.phone,u.role,u.locked,u.created_at,"
                    "pr.gender,pr.age,pr.address FROM accounts u "
                    "LEFT JOIN user_profiles pr ON pr.user_id=u.id "
                    "WHERE u.id=%s AND u.role='customer'", (account_id,))
        account = cur.fetchone()
        if not account:
            raise HTTPException(404, "Không tìm thấy tài khoản khách hàng.")
        cur.execute("SELECT locked,created_at FROM account_status_history WHERE user_id=%s ORDER BY id DESC LIMIT 10",
                    (account_id,))
        account["history"] = cur.fetchall()
        return account


@router.patch("/{account_id}")
def status(account_id: int, data: Status, request: Request):
    with transaction() as cur:
        actor = identity(cur, request, admin=True, lock=True)
        cur.execute("SELECT locked FROM accounts WHERE id=%s AND role='customer' FOR UPDATE", (account_id,))
        target = cur.fetchone()
        if not target:
            raise HTTPException(404, "Không tìm thấy tài khoản khách hàng.")
        if bool(target["locked"]) == data.locked:
            raise HTTPException(409, "Tài khoản không đủ điều kiện khóa." if data.locked
                                else "Tài khoản không đủ điều kiện mở khóa.")
        cur.execute("UPDATE accounts SET locked=%s WHERE id=%s", (data.locked, account_id))
        cur.execute("INSERT INTO account_status_history(user_id,actor_id,locked) VALUES(%s,%s,%s)",
                    (account_id, actor["id"], data.locked))
        if data.locked:
            cur.execute("DELETE FROM sessions WHERE user_id=%s", (account_id,))
    return {"message": "Đã cập nhật trạng thái."}
