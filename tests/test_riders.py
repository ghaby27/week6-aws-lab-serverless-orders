import json
import os

import pytest
from botocore.exceptions import ClientError

import onward_common

os.environ.setdefault("SENT_LOG_TABLE", "onward-unit-sent-log")
os.environ.setdefault("RIDERS_TOPIC_ARN", "arn:aws:sns:eu-west-1:000000000000:onward-unit-riders")
os.environ.setdefault("DELIVERIES_TABLE", "onward-unit-deliveries")

from conftest import load  # noqa: E402

rider_notifier = load("rider_notifier")
delivery_intake = load("delivery_intake")

DETAIL = {
    "eventId": "o-1#PLACED",
    "orderId": "o-1",
    "customerId": "cust-9",
    "description": "2 boxes",
    "address": "KG 7 Ave",
    "placedAt": "2026-12-18T09:00:00+00:00",
}


def sqs_event(*bodies):
    return {"Records": [{"messageId": f"m{i}", "body": b} for i, b in enumerate(bodies)]}


def envelope(detail=DETAIL):
    return json.dumps({"source": "onward.orders", "detail-type": "OrderPlaced", "detail": detail})


def conditional_failure():
    return ClientError({"Error": {"Code": "ConditionalCheckFailedException"}}, "PutItem")


class FakeSentLog:
    """Behaves like the sent-log table's conditional write."""

    def __init__(self):
        self.keys = set()

    def put_item(self, Item, ConditionExpression):
        if Item["eventKey"] in self.keys:
            raise conditional_failure()
        self.keys.add(Item["eventKey"])

    def delete_item(self, Key):
        self.keys.discard(Key["eventKey"])


class FakeSns:
    def __init__(self, fail=False):
        self.sent, self.fail = [], fail

    def publish(self, **kwargs):
        if self.fail:
            raise RuntimeError("SNS down")
        self.sent.append(kwargs)


@pytest.fixture
def notifier(monkeypatch):
    sns, log = FakeSns(), FakeSentLog()
    monkeypatch.setattr(rider_notifier, "sns", sns)
    monkeypatch.setattr(rider_notifier, "SENT_LOG", log)
    return sns, log


def test_riders_get_one_email_even_if_the_event_arrives_twice(notifier):
    sns, _ = notifier
    rider_notifier.handler(sqs_event(envelope()), None)
    rider_notifier.handler(sqs_event(envelope()), None)
    assert len(sns.sent) == 1


def test_rider_email_has_no_customer_details(notifier):
    sns, _ = notifier
    rider_notifier.handler(sqs_event(envelope()), None)
    text = sns.sent[0]["Message"]
    assert "KG 7 Ave" in text and "cust-9" not in text and "@" not in text


def test_failed_send_is_retried_later_and_not_lost(monkeypatch):
    log = FakeSentLog()
    monkeypatch.setattr(rider_notifier, "SENT_LOG", log)
    monkeypatch.setattr(rider_notifier, "sns", FakeSns(fail=True))
    result = rider_notifier.handler(sqs_event(envelope()), None)
    assert result == {"batchItemFailures": [{"itemIdentifier": "m0"}]}
    assert log.keys == set()  # claim released, so the retry will send

    sns = FakeSns()
    monkeypatch.setattr(rider_notifier, "sns", sns)
    assert rider_notifier.handler(sqs_event(envelope()), None) == {"batchItemFailures": []}
    assert len(sns.sent) == 1


def test_malformed_message_fails_alone(notifier):
    sns, _ = notifier
    result = rider_notifier.handler(sqs_event("not json", envelope()), None)
    assert result == {"batchItemFailures": [{"itemIdentifier": "m0"}]}
    assert len(sns.sent) == 1


class FakeDeliveries:
    def __init__(self):
        self.items = {}

    def put_item(self, Item, ConditionExpression):
        if Item["orderId"] in self.items:
            raise conditional_failure()
        self.items[Item["orderId"]] = Item


def test_intake_opens_delivery_without_customer_contact(monkeypatch):
    table = FakeDeliveries()
    monkeypatch.setattr(delivery_intake, "TABLE", table)
    assert delivery_intake.handler(sqs_event(envelope()), None) == {"batchItemFailures": []}
    item = table.items["o-1"]
    assert item["status"] == "OPEN"
    assert not any("email" in k.lower() or "name" == k.lower() for k in item)


def test_intake_repeat_is_harmless(monkeypatch):
    table = FakeDeliveries()
    monkeypatch.setattr(delivery_intake, "TABLE", table)
    delivery_intake.handler(sqs_event(envelope()), None)
    assert delivery_intake.handler(sqs_event(envelope()), None) == {"batchItemFailures": []}
    assert len(table.items) == 1


def test_groups_helper_still_importable():
    assert onward_common.groups({}) == set()
