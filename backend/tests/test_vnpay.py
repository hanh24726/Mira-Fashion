import os
import unittest
from datetime import datetime
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from backend.app.services import vnpay


@patch.dict(os.environ, {"VNPAY_TMN_CODE": "TEST", "VNPAY_HASH_SECRET": "test-secret",
                         "VNPAY_RETURN_URL": "https://example.com/api/vnpay/return"})
class VnpaySigningTests(unittest.TestCase):
    def test_payment_url_and_tampering(self):
        url = vnpay.payment_url("abc123", 299000, "127.0.0.1", datetime(2026, 1, 1))
        params = {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}
        self.assertEqual(params["vnp_Amount"], "29900000")
        self.assertEqual(params["vnp_CreateDate"], "20260101070000")
        self.assertTrue(vnpay.verify(params))
        params["vnp_Amount"] = "100"
        self.assertFalse(vnpay.verify(params))

    def test_missing_signature(self):
        self.assertFalse(vnpay.verify({"vnp_Amount": "100"}))
