"""Order status: mark an order delivered when the Deliveries service says so.

Part of the Orders service. It learns about the delivery only from the
OrderDelivered event on its own queue; it never reads the deliveries table.

The update only moves an order forwards (PLACED -> DELIVERED). A repeated or
late event finds it already delivered and does nothing. An event for an order
that does not exist fails, and after 3 tries lands in the dead-letter queue
where it can be inspected.
"""
import os

import boto3
from botocore.exceptions import ClientError

from onward_common import handle_sqs_batch, log

TABLE = boto3.resource("dynamodb").Table(os.environ["ORDERS_TABLE"])


class UnknownOrder(Exception):
    pass


def mark_delivered(detail, _envelope):
    order_id = detail["orderId"]
    try:
        TABLE.update_item(
            Key={"orderId": order_id},
            UpdateExpression="SET #s = :delivered, deliveredAt = :at, updatedAt = :at",
            ConditionExpression="attribute_exists(orderId) AND #s = :placed",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={
                ":delivered": "DELIVERED",
                ":placed": "PLACED",
                ":at": detail["deliveredAt"],
            },
            ReturnValuesOnConditionCheckFailure="ALL_OLD",
        )
        log.info("order %s marked delivered", order_id)
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
        current = exc.response.get("Item")
        if not current:
            raise UnknownOrder(order_id) from exc
        log.info("order %s already %s, repeat ignored", order_id, current["status"]["S"])


def handler(event, _context):
    return handle_sqs_batch(event, mark_delivered)
