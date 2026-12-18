"""Cognito post-confirmation trigger.

A customer who confirms their own sign-up joins the "customers" group. Nobody can
reach the "riders" group this way: riders are created by scripts/seed_riders.py.

While SES is in its sandbox it only delivers to verified addresses, so the new
customer is also sent an SES verification email. A failure there must not block
the sign-up, so it is logged and ignored.
"""
import logging
import os

import boto3

log = logging.getLogger()
log.setLevel(logging.INFO)

cognito = boto3.client("cognito-idp")
ses = boto3.client("sesv2")

CUSTOMERS_GROUP = os.environ.get("CUSTOMERS_GROUP", "customers")


def handler(event, _context):
    # Also fired after a password reset; only a first sign-up joins the group.
    if event.get("triggerSource") != "PostConfirmation_ConfirmSignUp":
        return event

    cognito.admin_add_user_to_group(
        UserPoolId=event["userPoolId"],
        Username=event["userName"],
        GroupName=CUSTOMERS_GROUP,
    )
    log.info("added user %s to %s", event["request"]["userAttributes"].get("sub"), CUSTOMERS_GROUP)

    email = event["request"]["userAttributes"].get("email")
    if email:
        try:
            ses.create_email_identity(EmailIdentity=email)
        except ses.exceptions.AlreadyExistsException:
            pass
        except Exception:  # never block a sign-up on the email verification request
            log.exception("could not request SES verification for the new customer")

    return event
