"""Deliveries API, for riders only.

GET  /deliveries                        open deliveries: what to deliver and where.
                                        Never who the customer is.
POST /deliveries/{orderId}/photo-url    a presigned S3 upload form, valid 5 minutes,
                                        for one photo of this delivery. The browser
                                        sends the file straight to S3; it never
                                        passes through this function.
POST /deliveries/{orderId}/complete     marks the delivery done once its photo is in
                                        S3. The first rider to complete it wins; a
                                        second attempt gets 409.

Completing only updates this service's own table. The deliveries-outbox
function announces OrderDelivered from the table's stream.
"""
import json
import os
import uuid
from datetime import datetime, timezone

import boto3
from boto3.dynamodb.conditions import Key
from botocore.config import Config
from botocore.exceptions import ClientError

from onward_common import Forbidden, error, log, require_group, response

TABLE = boto3.resource("dynamodb").Table(os.environ["DELIVERIES_TABLE"])
BUCKET = os.environ["PHOTOS_BUCKET"]
s3 = boto3.client(
    "s3",
    region_name=os.environ.get("AWS_REGION", os.environ.get("AWS_DEFAULT_REGION")),
    config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
)

RIDERS = "riders"
UPLOAD_SECONDS = 300
MAX_PHOTO_BYTES = 10 * 1024 * 1024
PHOTO_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
# What a rider may see. customerId is deliberately not here.
PUBLIC_FIELDS = ("orderId", "description", "address", "status", "createdAt")


def handler(event, _context):
    try:
        rider_id = require_group(event, RIDERS)
    except Forbidden:
        return error(403, "Only riders can use this route")

    method, resource = event.get("httpMethod"), event.get("resource", "")
    order_id = (event.get("pathParameters") or {}).get("orderId")
    if method == "GET" and resource == "/deliveries":
        return list_open()
    if method == "POST" and resource.endswith("/photo-url"):
        return photo_upload(order_id, event.get("body"))
    if method == "POST" and resource.endswith("/complete"):
        return complete(order_id, rider_id, event.get("body"))
    return error(404, "Not found")


def rider_view(item):
    return {k: item[k] for k in PUBLIC_FIELDS if k in item}


def list_open():
    result = TABLE.query(
        IndexName="byStatus",
        KeyConditionExpression=Key("status").eq("OPEN"),
        ScanIndexForward=True,
        Limit=50,
    )
    return response(200, {"deliveries": [rider_view(i) for i in result.get("Items", [])]})


def parse(raw_body):
    try:
        return json.loads(raw_body or "{}")
    except json.JSONDecodeError:
        return None


def photo_upload(order_id, raw_body):
    body = parse(raw_body)
    if body is None:
        return error(400, "Body must be JSON")
    content_type = body.get("contentType", "image/jpeg")
    if content_type not in PHOTO_TYPES:
        return error(400, f"contentType must be one of {sorted(PHOTO_TYPES)}")

    item = TABLE.get_item(Key={"orderId": order_id}).get("Item")
    if not item:
        return error(404, "No such delivery")
    if item["status"] != "OPEN":
        return error(409, "This delivery is already completed")

    key = f"deliveries/{order_id}/{uuid.uuid4()}.{PHOTO_TYPES[content_type]}"
    form = s3.generate_presigned_post(
        Bucket=BUCKET,
        Key=key,
        Fields={"Content-Type": content_type},
        Conditions=[
            {"Content-Type": content_type},
            ["content-length-range", 1, MAX_PHOTO_BYTES],
        ],
        ExpiresIn=UPLOAD_SECONDS,
    )
    return response(200, {"photoKey": key, "upload": form, "expiresIn": UPLOAD_SECONDS})


def complete(order_id, rider_id, raw_body):
    body = parse(raw_body)
    if body is None:
        return error(400, "Body must be JSON")
    photo_key = str(body.get("photoKey", ""))
    if not photo_key.startswith(f"deliveries/{order_id}/"):
        return error(400, "photoKey must be the key returned for this delivery")

    try:
        s3.head_object(Bucket=BUCKET, Key=photo_key)
    except ClientError:
        return error(400, "The photo has not been uploaded yet")

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        TABLE.update_item(
            Key={"orderId": order_id},
            UpdateExpression="SET #s = :delivered, photoKey = :photo, riderId = :rider, deliveredAt = :now",
            ConditionExpression="attribute_exists(orderId) AND #s = :open",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={
                ":delivered": "DELIVERED",
                ":open": "OPEN",
                ":photo": photo_key,
                ":rider": rider_id,
                ":now": now,
            },
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return error(409, "This delivery does not exist or is already completed")
        raise
    log.info("order %s delivered", order_id)
    return response(200, {"orderId": order_id, "status": "DELIVERED", "deliveredAt": now})
