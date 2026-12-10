"""
logic.py - the business rules behind the service tasks of Functionality 2.

Every function here has ONE job and works on plain Python dictionaries.
It knows nothing about Camunda, so it can be tested on its own (test_logic.py).
worker.py is the thin layer that connects these functions to the BPMN job types.

All money is in whole pence (BR-14). Commission rate is 5% (BR-06).
"""

COMMISSION_RATE = 0.05


# ---------------------------------------------------------------- orders ----
def check_order_reference(variables, orders):
    """Job type: check-order-reference  (BR-12 duplicate order reference).
    If the reference was seen before it is a duplicate. If not, record it as
    IN_PROGRESS so a second request with the same reference is caught."""
    ref = variables["orderRef"]
    if ref in orders:
        return {"alreadyProcessed": True}
    orders[ref] = {"orderRef": ref, "status": "IN_PROGRESS"}
    return {"alreadyProcessed": False}


def return_previous_result(variables, orders):
    """Job type: return-previous-result.
    For a duplicate: hand back what we already stored. Never processes again."""
    record = orders[variables["orderRef"]]
    return {"previousResult": {"orderRef": record["orderRef"], "status": record["status"]}}


# One function for every task that only changes the order status (no overlap).
STATUS_EXTRAS = {"PAYMENT_FAILED": {"basketKept": True}}  # BR: failed keeps the basket


def set_order_status(status, variables, orders):
    """Job types: mark-order-confirmed (CONFIRMED), set-payment-failed
    (PAYMENT_FAILED), set-payment-pending (PAYMENT_PENDING),
    set-canceled (CANCELLED). Same job, different status word."""
    ref = variables["orderRef"]
    orders.setdefault(ref, {"orderRef": ref})["status"] = status
    result = {"orderStatus": status}
    result.update(STATUS_EXTRAS.get(status, {}))
    return result


# --------------------------------------------------------------- gateway ----
def _valid_amount(variables):
    amount = variables.get("customerTotal")
    return isinstance(amount, int) and not isinstance(amount, bool) and amount > 0


def send_payment_request(variables):
    """Job type: send-payment-request.  SANDBOX gateway only (BR-08).
    Rules: an amount that is not a positive whole number of pence is declined (BR-14).
    The 'scenario' variable plays the part of a sandbox test card: it tells the
    simulated gateway how to behave, like Stripe's test card numbers do."""
    if not _valid_amount(variables):
        return {"paymentStatus": "DECLINED"}
    scenario = variables.get("scenario", "happy")
    attempts = variables.get("attempts", 0)
    outage = variables.get("outageRetries", 0)
    if scenario == "declined":
        status = "DECLINED"
    elif scenario == "declined-then-ok":
        status = "DECLINED" if attempts < 1 else "APPROVED"
    elif scenario == "unavailable":
        status = "UNAVAILABLE"
    elif scenario == "unavailable-twice":
        status = "UNAVAILABLE" if outage < 2 else "APPROVED"
    else:
        status = "APPROVED"
    return {"paymentStatus": status}


def void_payment(variables):
    """Job type: void-payment.  Cancels an approved payment (used when stock
    failed after approval). Same gateway rules as the charge: valid amount only."""
    if not _valid_amount(variables):
        raise ValueError("cannot void: customerTotal is not a positive whole number of pence")
    return {"paymentStatus": "VOIDED"}


# ----------------------------------------------------------------- stock ----
def deduct_stock(variables, stock):
    """Job type: deduct-stock.
    All-or-nothing: check EVERY item first; only if all are available reduce
    stock. Stock is tracked per producer (items carry producerId, not a product id)."""
    needed = {}
    for item in variables["items"]:
        needed[item["producerId"]] = needed.get(item["producerId"], 0) + item["quantity"]
    for producer, qty in needed.items():
        if stock.get(producer, 0) < qty:
            return {"stockOk": False}
    for producer, qty in needed.items():
        stock[producer] -= qty
    return {"stockOk": True}


# --------------------------------------------------------------- receipts ----
def build_receipt(variables):
    """Job type: issue-receipt.  Customer pays items + delivery (BR-07)."""
    return {"receipt": {
        "orderRef": variables["orderRef"],
        "itemSubtotal": variables["itemSubtotal"],
        "deliveryTotal": variables["deliveryTotal"],
        "customerTotal": variables["customerTotal"],
        "currency": "GBP (pence)",
    }}


# --------------------------------------------------------------- messages ----
CUSTOMER_TEXT = {
    "item-unavailable": "Sorry, an item in order {orderRef} is no longer available. Your payment will not be taken.",
    "payment-declined": "Your payment for order {orderRef} was declined. Please re-enter your payment details.",
    "payment-failed": "Payment for order {orderRef} failed. Your basket has been kept so you can try again.",
}


def build_customer_message(template, variables):
    """Job types: inform-item-unavailable, inform-customer-retry,
    inform-payment-failed. Same job (write the message), different template."""
    return {"customerMessage": CUSTOMER_TEXT[template].format(orderRef=variables["orderRef"])}


# ------------------------------------------------------------- settlement ----
def notify_producers(variables):
    """Job type: notify-producers.  One notice per producer with the amount due."""
    return {"producerNotices": [
        {"producerId": a["producerId"], "amountDue": a["amountDue"]}
        for a in variables["allocations"]
    ]}
