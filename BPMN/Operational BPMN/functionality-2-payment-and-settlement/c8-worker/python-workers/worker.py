"""
worker.py - connects the BPMN service-task job types to the rules in logic.py.

Run:  python3 worker.py      (leave it running; stop the Node worker first)

How to read this file: TASKS below is the whole story. One line per job type:
  job type in the BPMN  ->  which function in logic.py does the work.
Several job types may point at the same function (that is how overlap is avoided).
Tasks that send a message to the other pool also publish it here, because in
BPMN a send task is a service task: the job is the 'sending'.
"""
import asyncio
import logging

from pyzeebe import Job, ZeebeClient, ZeebeWorker, create_insecure_channel

import logic
import store

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("worker")

GRPC_ADDRESS = "localhost:26500"       # Camunda 8 Run (c8run) default
MESSAGE_TTL_MS = 5 * 60 * 1000         # a published message waits this long for its catch event

# These are created inside main(), once the program's event loop is running.
# (Creating them here, at import time, makes gRPC fail with "attached to a different loop".)
worker = None
client = None


async def publish(message_name, variables, extra=None):
    """Send a BPMN message. The correlation key is always orderRef (see the BPMN)."""
    await client.publish_message(
        name=message_name,
        correlation_key=str(variables["orderRef"]),
        variables={"orderRef": variables["orderRef"], **(extra or {})},
        time_to_live_in_milliseconds=MESSAGE_TTL_MS,
    )
    log.info("   message sent: %s (orderRef %s)", message_name, variables["orderRef"])


def register(job_type, run, message=None, message_extra=None):
    """Create one Camunda worker for one job type.
    run(variables) -> dict of variables to give back to the process.
    message: optional name of a BPMN message to publish after the work is done.
    message_extra(variables, result) -> extra variables to put on that message."""

    async def handler(job: Job):
        variables = job.variables
        log.info("[%s] order %s", job_type, variables.get("orderRef"))
        result = run(variables) or {}
        if message:
            extra = message_extra(variables, result) if message_extra else {}
            await publish(message, variables, extra)
        return result

    worker.task(task_type=job_type)(handler)


# ---- helpers that give logic.py functions their data (orders / stock) --------
def with_orders(fn):
    def run(variables):
        orders = store.load("orders.json", {})
        result = fn(variables, orders)
        store.save("orders.json", orders)
        return result
    return run


def with_status(status):
    return with_orders(lambda v, orders: logic.set_order_status(status, v, orders))


def with_stock(fn):
    def run(variables):
        stock = store.load("stock.json", dict(store.SEED_STOCK))
        result = fn(variables, stock)
        store.save("stock.json", stock)
        log.info("   stock now: %s", stock)
        return result
    return run


def customer_message(template):
    return lambda v: logic.build_customer_message(template, v)


# ------------------------------- THE MAP --------------------------------------
def register_all():
  # Payment process: duplicate check
  register("check-order-reference", with_orders(logic.check_order_reference))
  register("return-previous-result", with_orders(logic.return_previous_result))

  # Payment process: gateway and stock
  register("send-payment-request", logic.send_payment_request)
  register("deduct-stock", with_stock(logic.deduct_stock))
  register("void-payment", logic.void_payment)

  # Payment process: one function, four status words (no overlap)
  register("mark-order-confirmed", with_status("CONFIRMED"))
  register("set-payment-pending", with_status("PAYMENT_PENDING"))
  register("set-payment-failed", with_status("PAYMENT_FAILED"))
  register("set-canceled", with_status("CANCELLED"))

  # Payment process -> Customer pool: receipt, and one function for the three notices
  register("issue-receipt", logic.build_receipt, "receipt-issued",
           lambda v, r: r)
  register("inform-customer-retry", customer_message("payment-declined"), "payment-declined-retry",
           lambda v, r: r)
  register("inform-payment-failed", customer_message("payment-failed"), "payment-failed-notice",
           lambda v, r: r)
  register("inform-item-unavailable", customer_message("item-unavailable"), "item-unavailable-notice",
           lambda v, r: r)

  # Message end event at the end of the Payment pool: starts Settlement
  register("request-settlement", lambda v: {}, "settlement-requested",
           lambda v, r: {k: v[k] for k in ("producers", "commissionRate", "itemSubtotal",
                                           "deliveryTotal", "customerTotal") if k in v})

  # Customer pool: these send the customer's messages to the Payment pool
  register("send-payment-details", lambda v: {}, "payment-requested",
           lambda v, r: {k: v[k] for k in ("items", "deliveryFee", "commissionRate",
                                           "producers", "scenario") if k in v})
  register("send-new-payment-details", lambda v: {}, "new-payment-info")
  register("send-retry-request", lambda v: {}, "customer-retries-payment")

  # Settlement process
  register("notify-producers", logic.notify_producers)


async def main():
    global worker, client
    channel = create_insecure_channel(grpc_address=GRPC_ADDRESS)
    worker = ZeebeWorker(channel)
    client = ZeebeClient(channel)
    register_all()
    store.reset_stock()
    log.info("Stock reset to %s", store.SEED_STOCK)
    log.info("Python workers are running. Leave this window open. Press Ctrl+C to stop.")
    await worker.work()


if __name__ == "__main__":
    asyncio.run(main())
