import unittest
from decimal import Decimal
from unittest.mock import Mock

from fastapi import HTTPException
from backend.app.routers.shop import discount_for


class PromotionReuseTests(unittest.TestCase):
    def cursor(self, used):
        cur = Mock()
        cur.fetchone.side_effect = [
            {"id": 1, "kind": "percent", "amount": Decimal("10"), "usage_limit": 3},
            {"id": 4},
        ]
        cur.fetchall.return_value = [{"id": n} for n in range(used)]
        return cur

    def test_saved_code_can_be_reused_until_global_limit(self):
        self.assertEqual(discount_for(self.cursor(2), "SALE", Decimal("100000"), 7),
                         (1, Decimal("10000")))

    def test_exhausted_code_is_rejected(self):
        with self.assertRaises(HTTPException) as error:
            discount_for(self.cursor(3), "SALE", Decimal("100000"), 7)
        self.assertEqual(error.exception.status_code, 409)
