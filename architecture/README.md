# Architecture

Serverless, event-driven order and delivery service for Onward Logistics (Week 6).
Each diagram reads top to bottom. The source for all four is one draw.io file with one page per diagram.

| # | Diagram | Shows |
|---|---------|-------|
| 1 | [01-overview.png](01-overview.png) | Every part, what is public and what is private, and how the services talk through the event bus |
| 2 | [02-order-to-riders.png](02-order-to-riders.png) | A customer places an order, the order is announced, and every rider gets an email |
| 3 | [03-delivery-to-customer.png](03-delivery-to-customer.png) | A rider uploads a photo and completes the delivery, and the customer gets an email |
| 4 | [04-failures-and-deploy.png](04-failures-and-deploy.png) | Retries, dead-letter queues, idempotency and alarms, plus how the stack is deployed to test and prod |

## If one part fails

| Part down | What still works | What happens on recovery |
|-----------|------------------|--------------------------|
| Rider alerts | Orders are saved; OrderPlaced waits in its queue (up to 14 days) | Each rider gets one email, never two |
| Customer alerts | Riders keep delivering | Customers get their email, with no duplicates |
| Delivery intake | Orders and rider emails continue | Open jobs appear |
| Orders API | Open deliveries and both email flows continue | New orders are accepted again |
| Order-status updater | The customer email is not affected | The order shows Delivered |
| A message that always fails | Other messages keep flowing | After 3 tries it moves to the DLQ, the alarm emails the owner, and it is redriven after the fix |
| API crashes right after saving | The outbox Lambda reads the table's stream | The saved order is still announced (outbox) |

## Files

| File | Purpose |
|------|---------|
| `architecture.drawio` | Source for all four diagrams (one page each). Open it in draw.io or at app.diagrams.net. |
| `build-diagram.ps1` | Generates `architecture.drawio`. Edit it, then run it again rather than editing the XML by hand. |
| `export-png.ps1` | Exports each page to the numbered PNGs with headless Edge. |

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File architecture/build-diagram.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File architecture/export-png.ps1
```
