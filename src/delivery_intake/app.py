"""Delivery intake: turn each OrderPlaced event into an open delivery.

The Deliveries service never reads the orders table. It keeps its own copy of
what a rider needs: what to deliver and where. The customer is kept only as an
opaque ID, so the customer email can be sent when the delivery is completed;
no email address or name is stored here.

A conditional write makes a repeated event harmless.
"""
import os

import boto3
from botocore.exceptions import ClientError

from onward_common import handle_sqs_batch, log

TABLE = boto3.resource("dynamodb").Table(os.environ["DELIVERIES_TABLE"])


def to_delivery(detail):
    return {
        "orderId": detail["orderId"],
        "customerId": detail["customerId"],
        "description": detail["description"],
        "address": detail["address"],
        "status": "OPEN",
        "createdAt": detail["placedAt"],
        "sourceEventId": detail["eventId"],
    }


def intake(detail, _envelope):
    try:
        TABLE.put_item(Item=to_delivery(detail), ConditionExpression="attribute_not_exists(orderId)")
        log.info("delivery opened for order %s", detail["orderId"])
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
        log.info("order %s already open, repeat ignored", detail["orderId"])


def handler(event, _context):
    return handle_sqs_batch(event, intake)
