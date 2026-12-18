import json

import pytest

import onward_common
from conftest import api_event, load

orders_api = load("orders_api")
orders_outbox = load("orders_outbox")


@pytest.mark.parametrize("raw, expected", [
    ("customers", {"customers"}),
    ("[customers riders]", {"customers", "riders"}),
    ("customers,riders", {"customers", "riders"}),
    ("", set()),
])
def test_groups_accepts_every_claim_format(raw, expected):
    assert onward_common.groups(api_event("GET", raw)) == expected


def test_rider_token_is_refused_on_customer_route():
    result = orders_api.handler(api_event("POST", "riders", '{"description":"x","address":"y"}'), None)
    assert result["statusCode"] == 403


def test_token_without_group_is_refused():
    assert orders_api.handler(api_event("GET"), None)["statusCode"] == 403


class FakeTable:
    def __init__(self):
        self.items = []

    def put_item(self, Item, ConditionExpression):
        self.items.append(Item)


def test_place_order_saves_and_returns_201(monkeypatch):
    table = FakeTable()
    monkeypatch.setattr(orders_api, "TABLE", table)
    body = json.dumps({"description": "2 boxes", "address": "KG 7 Ave, Kigali"})
    result = orders_api.handler(api_event("POST", "customers", body, sub="cust-9"), None)

    assert result["statusCode"] == 201
    saved = table.items[0]
    assert saved["customerId"] == "cust-9"
    assert saved["status"] == "PLACED"
    assert json.loads(result["body"])["orderId"] == saved["orderId"]


@pytest.mark.parametrize("body", [None, "not json", '{"description":"x"}', '{"address":"y"}'])
def test_bad_order_is_rejected_with_400(monkeypatch, body):
    monkeypatch.setattr(orders_api, "TABLE", FakeTable())
    assert orders_api.handler(api_event("POST", "customers", body), None)["statusCode"] == 400


def stream_record(event_name="INSERT"):
    return {
        "eventName": event_name,
        "dynamodb": {"NewImage": {
            "orderId": {"S": "o-1"},
            "customerId": {"S": "cust-9"},
            "description": {"S": "2 boxes"},
            "address": {"S": "KG 7 Ave"},
            "status": {"S": "PLACED"},
            "createdAt": {"S": "2026-12-18T09:00:00+00:00"},
        }},
    }


def test_outbox_maps_row_to_order_placed_with_fixed_event_id():
    entry = orders_outbox.to_event(stream_record())
    detail = json.loads(entry["Detail"])
    assert entry["Source"] == "onward.orders"
    assert entry["DetailType"] == "OrderPlaced"
    assert entry["EventBusName"] == "onward-unit-events"
    assert detail["eventId"] == "o-1#PLACED"
    assert "email" not in json.dumps(detail).lower()


class FakeEvents:
    def __init__(self, failed=0):
        self.failed, self.calls = failed, []

    def put_events(self, Entries):
        self.calls.append(Entries)
        out = [{"EventId": "e"} for _ in Entries]
        for i in range(self.failed):
            out[i] = {"ErrorCode": "InternalFailure", "ErrorMessage": "x"}
        return {"FailedEntryCount": self.failed, "Entries": out}


def test_outbox_publishes_inserts_only(monkeypatch):
    fake = FakeEvents()
    monkeypatch.setattr(orders_outbox, "events", fake)
    result = orders_outbox.handler({"Records": [stream_record(), stream_record("MODIFY")]}, None)
    assert result == {"published": 1}


def test_outbox_raises_on_partial_failure_so_lambda_retries(monkeypatch):
    monkeypatch.setattr(orders_outbox, "events", FakeEvents(failed=1))
    with pytest.raises(RuntimeError):
        orders_outbox.handler({"Records": [stream_record()]}, None)
