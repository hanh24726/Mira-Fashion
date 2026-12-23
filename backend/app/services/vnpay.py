"""VNPAY PAY 2.1.0 signing helpers. Secrets stay on the server."""
import hashlib
import hmac
import os
from datetime import timedelta, timezone
from urllib.parse import urlencode

VIETNAM = timezone(timedelta(hours=7))


def configured():
    return all(os.getenv(key, "").strip() for key in
               ("VNPAY_TMN_CODE", "VNPAY_HASH_SECRET", "VNPAY_RETURN_URL"))


def encode(params):
    return urlencode(sorted((k, str(v)) for k, v in params.items()
                            if v is not None and str(v) != ""))


def signature(params):
    return hmac.new(os.environ["VNPAY_HASH_SECRET"].encode(),
                    encode(params).encode(), hashlib.sha512).hexdigest()


def verify(params):
    supplied = params.get("vnp_SecureHash", "")
    fields = {k: v for k, v in params.items()
              if k.startswith("vnp_") and k not in {"vnp_SecureHash", "vnp_SecureHashType"}}
    return bool(supplied) and hmac.compare_digest(signature(fields), supplied.lower())


def payment_url(ref, amount, ip, created):
    local = created.replace(tzinfo=timezone.utc).astimezone(VIETNAM)
    params = {
        "vnp_Version": "2.1.0", "vnp_Command": "pay",
        "vnp_TmnCode": os.environ["VNPAY_TMN_CODE"],
        "vnp_Amount": int(amount * 100), "vnp_CurrCode": "VND",
        "vnp_TxnRef": ref, "vnp_OrderInfo": "Thanh toan don hang " + ref,
        "vnp_OrderType": "other", "vnp_Locale": "vn",
        "vnp_ReturnUrl": os.environ["VNPAY_RETURN_URL"],
        "vnp_IpAddr": ip, "vnp_CreateDate": local.strftime("%Y%m%d%H%M%S"),
        "vnp_ExpireDate": (local + timedelta(minutes=15)).strftime("%Y%m%d%H%M%S"),
    }
    params["vnp_SecureHash"] = signature(params)
    url = os.getenv("VNPAY_PAY_URL", "https://sandbox.vnpayment.vn/paymentv2/vpcpay.html")
    return url + "?" + encode(params)
