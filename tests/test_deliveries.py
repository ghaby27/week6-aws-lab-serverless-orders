import json
import os

import pytest
from botocore.exceptions import ClientError

os.environ.setdefault("DELIVERIES_TABLE", "onward-unit-deliveries")
os.environ.setdefault("PHOTOS_BUCKET", "onward-unit-photos")
os.environ.setdefault("EVENT_BUS_NAME", "onward-unit-events")

from conftest import api_event, load  # noqa: E402

deliveries_api = load("deliveries_api")
deliveries_outbox = load("deliveries_outbox")

OPEN = {
    "orderId": "o-1", "customerId": "cust-9", "description": "2 boxes",
    "address": "KG 7 Ave", "status": "OPEN", "createdAt": "2026-12-18T09:00:00+00:00",
}


def route(method, resource, groups="riders", body=None, order_id="o-1"):
    event = api_event(method, groups, body, sub="rider-1")
    event["resource"] = resource
    event["pathParameters"] = {"orderId": order_id} if "{orderId}" in resource else None
    return event


def conditional_failure():
    return ClientError({"Error": {"Code": "ConditionalCheckFailedException"}}, "UpdateItem")


class FakeTable:
    def __init__(self, *items):
        self.items = {i["orderId"]: dict(i) for i in items}

    def query(self, **_):
        return {"Items": [i for i in self.items.values() if i["status"] == "OPEN"]}

    def get_item(self, Key):
        item = self.items.get(Key["orderId"])
        return {"Item": item} if item else {}

    def update_item(self, Key, ExpressionAttributeValues, **_):
        item = self.items.get(Key["orderId"])
        if not item or item["status"] != "OPEN":
            raise conditional_failure()
        item.update(status="DELIVERED", photoKey=ExpressionAttributeValues[":photo"])


class FakeS3:
    def __init__(self, uploaded=()):
        self.uploaded = set(uploaded)

    def generate_presigned_post(self, Bucket, Key, Fields, Conditions, ExpiresIn):
        return {"url": f"https://{Bucket}.s3.amazonaws.com/", "fields": {"key": Key, **Fields}}

    def head_object(self, Bucket, Key):
        if Key not in self.uploaded:
            raise ClientError({"Error": {"Code": "404"}}, "HeadObject")
        return {}


@pytest.fixture
def api(monkeypatch):
    table, s3 = FakeTable(OPEN), FakeS3()
    monkeypatch.setattr(deliveries_api, "TABLE", table)
    monkeypatch.setattr(deliveries_api, "s3", s3)
    return table, s3


def body_of(result):
    return json.loads(result["body"])


def test_customer_token_is_refused_on_rider_routes(api):
    for resource in ("/deliveries", "/deliveries/{orderId}/complete"):
        method = "GET" if resource == "/deliveries" else "POST"
        assert deliveries_api.handler(route(method, resource, groups="customers"), None)["statusCode"] == 403


def test_open_list_never_shows_the_customer(api):
    result = deliveries_api.handler(route("GET", "/deliveries"), None)
    deliveries = body_of(result)["deliveries"]
    assert deliveries and all("customerId" not in d for d in deliveries)
    assert "cust-9" not in result["body"]


def test_photo_url_is_a_presigned_form_for_this_delivery(api):
    result = deliveries_api.handler(route("POST", "/deliveries/{orderId}/photo-url", body='{"contentType":"image/png"}'), None)
    data = body_of(result)
    assert result["statusCode"] == 200
    assert data["photoKey"].startswith("deliveries/o-1/") and data["photoKey"].endswith(".png")
    assert data["upload"]["fields"]["key"] == data["photoKey"]


def test_photo_url_rejects_non_images(api):
    result = deliveries_api.handler(route("POST", "/deliveries/{orderId}/photo-url", body='{"contentType":"text/html"}'), None)
    assert result["statusCode"] == 400


def test_complete_needs_the_photo_to_be_uploaded(api):
    body = json.dumps({"photoKey": "deliveries/o-1/abc.jpg"})
    assert deliveries_api.handler(route("POST", "/deliveries/{orderId}/complete", body=body), None)["statusCode"] == 400


def test_complete_rejects_a_photo_from_another_delivery(api):
    table, s3 = api
    s3.uploaded.add("deliveries/o-2/abc.jpg")
    body = json.dumps({"photoKey": "deliveries/o-2/abc.jpg"})
    assert deliveries_api.handler(route("POST", "/deliveries/{orderId}/complete", body=body), None)["statusCode"] == 400


def test_first_rider_completes_second_gets_409(api):
    table, s3 = api
    s3.uploaded.add("deliveries/o-1/abc.jpg")
    body = json.dumps({"photoKey": "deliveries/o-1/abc.jpg"})
    first = deliveries_api.handler(route("POST", "/deliveries/{orderId}/complete", body=body), None)
    second = deliveries_api.handler(route("POST", "/deliveries/{orderId}/complete", body=body), None)
    assert first["statusCode"] == 200 and table.items["o-1"]["status"] == "DELIVERED"
    assert second["statusCode"] == 409


def stream_record(old_status, new_status, event_name="MODIFY"):
    def image(status):
        return {
            "orderId": {"S": "o-1"}, "customerId": {"S": "cust-9"}, "status": {"S": status},
            "deliveredAt": {"S": "2026-12-18T10:00:00+00:00"}, "photoKey": {"S": "deliveries/o-1/abc.jpg"},
        }
    return {"eventName": event_name, "dynamodb": {"OldImage": image(old_status), "NewImage": image(new_status)}}


class FakeEvents:
    def __init__(self):
        self.calls = []

    def put_events(self, Entries):
        self.calls.append(Entries)
        return {"FailedEntryCount": 0, "Entries": [{"EventId": "e"} for _ in Entries]}


def test_outbox_announces_completion_once_with_fixed_id(monkeypatch):
    fake = FakeEvents()
    monkeypatch.setattr(deliveries_outbox, "events", fake)
    records = [stream_record("OPEN", "DELIVERED"), stream_record("DELIVERED", "DELIVERED"), stream_record("OPEN", "OPEN")]
    assert deliveries_outbox.handler({"Records": records}, None) == {"published": 1}
    entry = fake.calls[0][0]
    detail = json.loads(entry["Detail"])
    assert (entry["Source"], entry["DetailType"]) == ("onward.deliveries", "OrderDelivered")
    assert detail["eventId"] == "o-1#DELIVERED" and detail["customerId"] == "cust-9"
