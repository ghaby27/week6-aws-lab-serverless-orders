"""Orders API, for customers only.

POST /orders  saves a new order and returns 201. That is all it does: it never
              emails anyone or calls another part. The orders-outbox function
              announces the saved order from the table's stream.
GET  /orders  lists the caller's own orders, newest first.
"""
import json
import os
import uuid
from datetime import datetime, timezone

import boto3
from boto3.dynamodb.conditions import Key

from onward_common import Forbidden, error, log, require_group, response

TABLE = boto3.resource("dynamodb").Table(os.environ["ORDERS_TABLE"])
CUSTOMERS = "customers"
MAX_TEXT = 500


def handler(event, _context):
    try:
        customer_id = require_group(event, CUSTOMERS)
    except Forbidden:
        return error(403, "Only customers can use this route")

    method = event.get("httpMethod")
    if method == "POST":
        return place_order(customer_id, event.get("body"))
    if method == "GET":
        return list_orders(customer_id)
    return error(405, "Method not allowed")


def place_order(customer_id, raw_body):
    try:
        body = json.loads(raw_body or "{}")
    except json.JSONDecodeError:
        return error(400, "Body must be JSON")

    description = str(body.get("description", "")).strip()
    address = str(body.get("address", "")).strip()
    if not description or not address:
        return error(400, "description and address are required")
    if len(description) > MAX_TEXT or len(address) > MAX_TEXT:
        return error(400, f"description and address must be at most {MAX_TEXT} characters")

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    order = {
        "orderId": str(uuid.uuid4()),
        "customerId": customer_id,
        "description": description,
        "address": address,
        "status": "PLACED",
        "createdAt": now,
        "updatedAt": now,
    }
    TABLE.put_item(Item=order, ConditionExpression="attribute_not_exists(orderId)")
    log.info("order %s placed", order["orderId"])
    return response(201, order)


def list_orders(customer_id):
    result = TABLE.query(
        IndexName="byCustomer",
        KeyConditionExpression=Key("customerId").eq(customer_id),
        ScanIndexForward=False,
        Limit=50,
    )
    return response(200, {"orders": result.get("Items", [])})
