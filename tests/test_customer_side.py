import json
import os

import pytest
from botocore.exceptions import ClientError

os.environ.setdefault("SENT_LOG_TABLE", "onward-unit-sent-log")
os.environ.setdefault("USER_POOL_ID", "eu-west-1_unit")
os.environ.setdefault("SENDER_EMAIL", "sender@example.com")
os.environ.setdefault("ORDERS_TABLE", "onward-unit-orders")

from conftest import load  # noqa: E402
from test_riders import FakeSentLog, sqs_event  # noqa: E402

customer_notifier = load("customer_notifier")
order_status = load("order_status_updater")

DETAIL = {
    "eventId": "o-1#DELIVERED", "orderId": "o-1", "customerId": "cust-9",
    "description": "2 boxes", "deliveredAt": "2026-12-18T10:00:00+00:00",
    "photoKey": "deliveries/o-1/abc.jpg",
}


def envelope(detail=DETAIL):
    return json.dumps({"source": "onward.deliveries", "detail-type": "OrderDelivered", "detail": detail})


class FakeCognito:
    def __init__(self, users):
        self.users = users

    def list_users(self, UserPoolId, Filter, Limit):
        sub = Filter.split('"')[1]
        email = self.users.get(sub)
        return {"Users": [{"Attributes": [{"Name": "sub", "Value": sub}, {"Name": "email", "Value": email}]}] if email else []}


class FakeSes:
    def __init__(self):
        self.sent = []

    def send_email(self, **kwargs):
        self.sent.append(kwargs)


@pytest.fixture
def notifier(monkeypatch):
    ses = FakeSes()
    monkeypatch.setattr(customer_notifier, "ses", ses)
    monkeypatch.setattr(customer_notifier, "cognito", FakeCognito({"cust-9": "cust9@example.com", "cust-2": "other@example.com"}))
    monkeypatch.setattr(customer_notifier, "SENT_LOG", FakeSentLog())
    return ses


def test_only_the_ordering_customer_is_emailed_once(notifier):
    customer_notifier.handler(sqs_event(envelope(), envelope()), None)
    assert len(notifier.sent) == 1
    assert notifier.sent[0]["Destination"]["ToAddresses"] == ["cust9@example.com"]
    assert notifier.sent[0]["FromEmailAddress"] == "sender@example.com"


def test_unknown_customer_fails_alone_for_the_dead_letter_queue(notifier):
    stranger = dict(DETAIL, eventId="o-9#DELIVERED", customerId="nobody")
    result = customer_notifier.handler(sqs_event(envelope(stranger), envelope()), None)
    assert result == {"batchItemFailures": [{"itemIdentifier": "m0"}]}
    assert len(notifier.sent) == 1


class FakeOrders:
    def __init__(self, **orders):
        self.orders = orders

    def update_item(self, Key, ExpressionAttributeValues, **_):
        status = self.orders.get(Key["orderId"])
        if status != "PLACED":
            response = {"Error": {"Code": "ConditionalCheckFailedException"}}
            if status:
                response["Item"] = {"status": {"S": status}}
            raise ClientError(response, "UpdateItem")
        self.orders[Key["orderId"]] = "DELIVERED"


def test_order_moves_to_delivered_and_repeat_is_harmless(monkeypatch):
    table = FakeOrders(**{"o-1": "PLACED"})
    monkeypatch.setattr(order_status, "TABLE", table)
    assert order_status.handler(sqs_event(envelope(), envelope()), None) == {"batchItemFailures": []}
    assert table.orders["o-1"] == "DELIVERED"


def test_event_for_missing_order_fails_for_inspection(monkeypatch):
    monkeypatch.setattr(order_status, "TABLE", FakeOrders())
    assert order_status.handler(sqs_event(envelope()), None) == {"batchItemFailures": [{"itemIdentifier": "m0"}]}
