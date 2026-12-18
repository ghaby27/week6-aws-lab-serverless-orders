"""Orders outbox: announce every saved order as an OrderPlaced event.

Triggered by the orders table's stream (new rows only, see the filter in the
template), so an order that was saved is announced even if the API stopped
right after saving it.

If publishing fails the whole batch is retried: Lambda splits it in two on
each error and gives up after 5 tries, sending a pointer to the failed records
to the outbox-failures queue. A record that is published twice carries the same
eventId, so consumers treat the second copy as a repeat.
"""
import json
import os

import boto3
from boto3.dynamodb.types import TypeDeserializer

from onward_common import log

events = boto3.client("events")
BUS = os.environ["EVENT_BUS_NAME"]
SOURCE = "onward.orders"
DETAIL_TYPE = "OrderPlaced"
_deserializer = TypeDeserializer()


def to_event(record):
    """Turn one stream record into an OrderPlaced entry for PutEvents."""
    image = record["dynamodb"]["NewImage"]
    order = {key: _deserializer.deserialize(value) for key, value in image.items()}
    detail = {
        "eventId": f"{order['orderId']}#PLACED",
        "orderId": order["orderId"],
        "customerId": order["customerId"],
        "description": order["description"],
        "address": order["address"],
        "placedAt": order["createdAt"],
    }
    return {
        "Source": SOURCE,
        "DetailType": DETAIL_TYPE,
        "Detail": json.dumps(detail),
        "EventBusName": BUS,
    }


def handler(event, _context):
    entries = [to_event(r) for r in event.get("Records", []) if r.get("eventName") == "INSERT"]
    for start in range(0, len(entries), 10):  # PutEvents takes at most 10 entries
        batch = entries[start:start + 10]
        result = events.put_events(Entries=batch)
        if result.get("FailedEntryCount"):
            failed = [e for e in result["Entries"] if e.get("ErrorCode")]
            # Raising makes Lambda retry the batch; a partial failure must not pass silently.
            raise RuntimeError(f"{len(failed)} of {len(batch)} events not accepted: {failed[:3]}")
    log.info("published %d OrderPlaced events", len(entries))
    return {"published": len(entries)}
