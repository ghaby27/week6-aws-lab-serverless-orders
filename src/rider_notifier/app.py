"""Rider alerts: email every rider when an order is placed.

Reads OrderPlaced from its own queue and publishes one message to the riders
topic, which every seeded rider is subscribed to. The email says what to
deliver and where, never who the customer is.

The sent log makes this safe to repeat: a retried, duplicated or replayed event
sends nothing the second time.
"""
import os

import boto3

from onward_common import handle_sqs_batch, log, run_once

sns = boto3.client("sns")
SENT_LOG = boto3.resource("dynamodb").Table(os.environ["SENT_LOG_TABLE"])
TOPIC_ARN = os.environ["RIDERS_TOPIC_ARN"]


def email_text(detail):
    return (
        "A new Onward order is waiting for a rider.\n\n"
        f"Order: {detail['orderId']}\n"
        f"What: {detail['description']}\n"
        f"Deliver to: {detail['address']}\n\n"
        "Sign in to the Onward app to see open orders and complete this one."
    )


def notify(detail, _envelope):
    def send():
        sns.publish(
            TopicArn=TOPIC_ARN,
            Subject="New Onward order waiting",
            Message=email_text(detail),
        )
        log.info("riders told about order %s", detail["orderId"])

    run_once(SENT_LOG, f"rider-alert#{detail['eventId']}", send)


def handler(event, _context):
    return handle_sqs_batch(event, notify)
