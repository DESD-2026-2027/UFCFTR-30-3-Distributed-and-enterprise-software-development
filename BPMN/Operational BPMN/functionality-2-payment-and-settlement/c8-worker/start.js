// It is stand-in test code only: it starts test orders for the Customer process so the operational BPMN
// can be run in Camunda 8.6. The BPMN models themselves are the student's own work.
// STUDENT: add one or two lines here in your own words explaining what this file does.
//   node start.js happy
//   node start.js declined
//   node start.js declined-then-ok
//   node start.js unavailable
//   node start.js unavailable-twice
//   node start.js outofstock
//   node start.js duplicate
//   node start.js return ORD-123456     (customer comes back within 24 hours)

const { Camunda8 } = require('@camunda8/sdk');

const CUSTOMER_PROCESS_ID = 'customer-payment'; // change if your Customer pool has a different Process ID

const c8 = new Camunda8({
  ZEEBE_GRPC_ADDRESS: 'localhost:26500',
  CAMUNDA_SECURE_CONNECTION: false,
  ZEEBE_INSECURE_CONNECTION: true,
  CAMUNDA_AUTH_STRATEGY: 'NONE',
});
const zeebe = c8.getZeebeGrpcApiClient();

async function main() {
  const mode = process.argv[2] || 'happy';

  if (mode === 'return') {
    const orderRef = process.argv[3];
    if (!orderRef) throw new Error('Usage: node start.js return ORD-123456');
    await zeebe.publishMessage({
      name: 'customer-returns-to-retry',
      correlationKey: orderRef,
      variables: { orderRef },
      timeToLive: 5 * 60 * 1000,
    });
    console.log(`Customer returned for order ${orderRef}`);
    return;
  }

  const orderRef = `ORD-${Date.now()}`;

  // The Python worker decides stock for real, so the out-of-stock test must ask for more than is on the shelf.
  const items = mode === 'outofstock'
    ? [{ producerId: 'farm-a', price: 40, quantity: 999 }, { producerId: 'bakery-b', price: 20, quantity: 1 }]
    : [{ producerId: 'farm-a', price: 40, quantity: 1 }, { producerId: 'bakery-b', price: 20, quantity: 1 }];

  const startOrder = () => zeebe.createProcessInstance({
    bpmnProcessId: CUSTOMER_PROCESS_ID,
    variables: {
      orderRef,
      scenario: mode,
      items,
      deliveryFee: 5,
      commissionRate: 0.05,
      // one entry per producer, amounts in pence
      producers: [
        { producerId: 'farm-a', itemSubtotal: 4000, deliveryFee: 300 },
        { producerId: 'bakery-b', itemSubtotal: 2000, deliveryFee: 200 },
      ],
    },
  });

  const res = await startOrder();
  console.log(`Started ${mode} run.  Order reference: ${orderRef}`);
  console.log(`Process instance key: ${res.processInstanceKey}`);

  // Duplicate test: send the SAME order reference a second time once the first order has finished.
  if (mode === 'duplicate') {
    console.log('Waiting 10 seconds, then sending the same order reference again...');
    await new Promise((r) => setTimeout(r, 10000));
    const again = await startOrder();
    console.log(`Second request, same reference ${orderRef}.  Process instance key: ${again.processInstanceKey}`);
  }
}

main()
  .then(() => setTimeout(() => process.exit(0), 500))
  .catch((e) => { console.error('Could not start:', e.message); process.exit(1); });