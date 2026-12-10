import unittest
import logic as L


class T(unittest.TestCase):
    def test_duplicate(self):
        orders = {}
        self.assertFalse(L.check_order_reference({"orderRef": "A"}, orders)["alreadyProcessed"])
        self.assertTrue(L.check_order_reference({"orderRef": "A"}, orders)["alreadyProcessed"])
        self.assertEqual(L.return_previous_result({"orderRef": "A"}, orders)["previousResult"]["status"], "IN_PROGRESS")

    def test_status(self):
        orders = {"A": {"orderRef": "A", "status": "IN_PROGRESS"}}
        self.assertEqual(L.set_order_status("CONFIRMED", {"orderRef": "A"}, orders)["orderStatus"], "CONFIRMED")
        self.assertTrue(L.set_order_status("PAYMENT_FAILED", {"orderRef": "A"}, orders)["basketKept"])
        self.assertEqual(orders["A"]["status"], "PAYMENT_FAILED")

    def test_gateway(self):
        v = {"customerTotal": 6500}
        self.assertEqual(L.send_payment_request(v)["paymentStatus"], "APPROVED")
        self.assertEqual(L.send_payment_request({**v, "scenario": "declined-then-ok", "attempts": 0})["paymentStatus"], "DECLINED")
        self.assertEqual(L.send_payment_request({**v, "scenario": "declined-then-ok", "attempts": 1})["paymentStatus"], "APPROVED")
        self.assertEqual(L.send_payment_request({**v, "scenario": "unavailable-twice", "outageRetries": 1})["paymentStatus"], "UNAVAILABLE")
        self.assertEqual(L.send_payment_request({**v, "scenario": "unavailable-twice", "outageRetries": 2})["paymentStatus"], "APPROVED")
        self.assertEqual(L.send_payment_request({"customerTotal": 12.5})["paymentStatus"], "DECLINED")  # BR-14
        self.assertEqual(L.send_payment_request({"customerTotal": 0})["paymentStatus"], "DECLINED")

    def test_stock(self):
        stock = {"farm-a": 5, "bakery-b": 1}
        ok = {"items": [{"producerId": "farm-a", "quantity": 2}, {"producerId": "bakery-b", "quantity": 1}]}
        self.assertTrue(L.deduct_stock(ok, stock)["stockOk"])
        self.assertEqual(stock, {"farm-a": 3, "bakery-b": 0})
        short = {"items": [{"producerId": "farm-a", "quantity": 1}, {"producerId": "bakery-b", "quantity": 1}]}
        self.assertFalse(L.deduct_stock(short, stock)["stockOk"])
        self.assertEqual(stock, {"farm-a": 3, "bakery-b": 0})  # all-or-nothing: nothing taken

    def test_messages_and_receipt(self):
        self.assertIn("A1", L.build_customer_message("payment-failed", {"orderRef": "A1"})["customerMessage"])
        r = L.build_receipt({"orderRef": "A1", "itemSubtotal": 6000, "deliveryTotal": 500, "customerTotal": 6500})
        self.assertEqual(r["receipt"]["customerTotal"], 6500)

    def test_notify(self):
        n = L.notify_producers({"allocations": [{"producerId": "farm-a", "commission": 200, "amountDue": 4100}]})
        self.assertEqual(n["producerNotices"], [{"producerId": "farm-a", "amountDue": 4100}])


unittest.main(verbosity=1)
