"""Customer alerts: tell the one customer who made the order that it arrived.

Reads OrderDelivered from its own queue. The event carries only the
customer's opaque ID; the email address is looked up in Cognito here, so it
never travels through the Deliveries service or the event bus.

The sent log makes a retried, duplicated or replayed event send nothing more.
"""
import os

import boto3

from onward_common import handle_sqs_batch, log, run_once

cognito = boto3.client("cognito-idp")
ses = boto3.client("sesv2")
SENT_LOG = boto3.resource("dynamodb").Table(os.environ["SENT_LOG_TABLE"])
USER_POOL_ID = os.environ["USER_POOL_ID"]
SENDER = os.environ["SENDER_EMAIL"]


class UnknownCustomer(Exception):
    """No Cognito user has this ID; the message goes to the dead-letter queue."""


def customer_email(customer_id):
    users = cognito.list_users(
        UserPoolId=USER_POOL_ID,
        Filter=f'sub = "{customer_id}"',
        Limit=1,
    )["Users"]
    if not users:
        raise UnknownCustomer(customer_id)
    attrs = {a["Name"]: a["Value"] for a in users[0]["Attributes"]}
    return attrs["email"]


def email_text(detail):
    what = f" ({detail['description']})" if detail.get("description") else ""
    return (
        f"Good news: your Onward order {detail['orderId']}{what} was delivered "
        f"at {detail['deliveredAt']}.\n\n"
        "The rider photographed the parcel at your door as proof of delivery.\n"
        "Sign in to the Onward app to see the order marked as delivered."
    )


def notify(detail, _envelope):
    def send():
        to = customer_email(detail["customerId"])
        ses.send_email(
            FromEmailAddress=SENDER,
            Destination={"ToAddresses": [to]},
            Content={"Simple": {
                "Subject": {"Data": "Your Onward order has been delivered"},
                "Body": {"Text": {"Data": email_text(detail)}},
            }},
        )
        log.info("customer told about order %s", detail["orderId"])

    run_once(SENT_LOG, f"customer-alert#{detail['eventId']}", send)


def handler(event, _context):
    return handle_sqs_batch(event, notify)
