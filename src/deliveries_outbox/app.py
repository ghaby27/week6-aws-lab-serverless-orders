"""Deliveries outbox: announce every completed delivery as OrderDelivered.

Triggered by the deliveries table's stream. The template's filter passes only
updates where the status went from OPEN to DELIVERED, so new rows from intake
never reach this function.

Retries work as in the orders outbox: the batch is split and retried up to 5
times, then a pointer goes to the outbox-failures queue. The row itself still
says DELIVERED, so it can be republished from the table. The fixed eventId
makes a second copy harmless.
"""
import json
import os

import boto3
from boto3.dynamodb.types import TypeDeserializer

from onward_common import log, publish_all

events = boto3.client("events")
BUS = os.environ["EVENT_BUS_NAME"]
SOURCE = "onward.deliveries"
DETAIL_TYPE = "OrderDelivered"
_deserializer = TypeDeserializer()


def _image(record, name):
    raw = record["dynamodb"].get(name) or {}
    return {key: _deserializer.deserialize(value) for key, value in raw.items()}


def is_completion(record):
    return (
        record.get("eventName") == "MODIFY"
        and _image(record, "OldImage").get("status") == "OPEN"
        and _image(record, "NewImage").get("status") == "DELIVERED"
    )


def to_event(record):
    delivery = _image(record, "NewImage")
    detail = {
        "eventId": f"{delivery['orderId']}#DELIVERED",
        "orderId": delivery["orderId"],
        "customerId": delivery["customerId"],
        "description": delivery.get("description", ""),
        "deliveredAt": delivery["deliveredAt"],
        "photoKey": delivery["photoKey"],
    }
    return {
        "Source": SOURCE,
        "DetailType": DETAIL_TYPE,
        "Detail": json.dumps(detail),
        "EventBusName": BUS,
    }


def handler(event, _context):
    # The filter already does this; checking again keeps the function safe on its own.
    entries = [to_event(r) for r in event.get("Records", []) if is_completion(r)]
    published = publish_all(events, entries)
    log.info("published %d OrderDelivered events", published)
    return {"published": published}
