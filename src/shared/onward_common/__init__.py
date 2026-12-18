"""Code shared by every function, packaged as one Lambda layer."""
import json
import logging
from decimal import Decimal

log = logging.getLogger()
log.setLevel(logging.INFO)

CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Authorization,Content-Type",
    "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
}


class Forbidden(Exception):
    """The caller is signed in but not in the group this route needs."""


def claims(event):
    """The Cognito ID-token claims API Gateway verified for this request."""
    return ((event.get("requestContext") or {}).get("authorizer") or {}).get("claims") or {}


def groups(event):
    """The caller's Cognito groups.

    A REST API passes claims as strings, so a list arrives as "riders" or
    "[customers riders]" or "customers,riders". All forms are accepted.
    """
    raw = claims(event).get("cognito:groups") or ""
    if isinstance(raw, list):
        return {str(g) for g in raw}
    cleaned = raw.strip().strip("[]").replace(",", " ")
    return {g for g in cleaned.split() if g}


def require_group(event, group):
    """Return the caller's user ID (sub), or raise Forbidden.

    The page decides what to show, but this check decides what is allowed:
    a rider's token on a customer route is refused here whatever the page does.
    """
    if group not in groups(event):
        raise Forbidden(group)
    return claims(event)["sub"]


def _default(value):
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    raise TypeError(f"not JSON serialisable: {type(value).__name__}")


def response(status, body=None):
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json", **CORS_HEADERS},
        "body": json.dumps(body if body is not None else {}, default=_default),
    }


def error(status, message):
    return response(status, {"message": message})


# ---------------------------------------------------------------------------
# Outbox publishing
# ---------------------------------------------------------------------------

def publish_all(events_client, entries):
    """Send entries to EventBridge, 10 at a time, and raise if any is refused.

    PutEvents can succeed as a call while refusing single entries, so the
    result is checked: raising makes Lambda retry the stream batch instead of
    losing an event silently.
    """
    for start in range(0, len(entries), 10):
        batch = entries[start:start + 10]
        result = events_client.put_events(Entries=batch)
        if result.get("FailedEntryCount"):
            failed = [e for e in result["Entries"] if e.get("ErrorCode")]
            raise RuntimeError(f"{len(failed)} of {len(batch)} events not accepted: {failed[:3]}")
    return len(entries)


# ---------------------------------------------------------------------------
# Queue consumers
# ---------------------------------------------------------------------------

def handle_sqs_batch(event, handle):
    """Run handle(detail, envelope) for each EventBridge event in an SQS batch.

    Returns a partial batch response: only the messages that failed go back to
    the queue (and, after 3 tries, to its dead-letter queue). One bad message
    never holds up the good ones next to it.
    """
    failures = []
    for record in event.get("Records", []):
        try:
            envelope = json.loads(record["body"])
            handle(envelope["detail"], envelope)
        except Exception:
            log.exception("message %s failed", record.get("messageId"))
            failures.append({"itemIdentifier": record["messageId"]})
    return {"batchItemFailures": failures}


def run_once(table, key, action, keep_days=30):
    """Do action() at most once for key, using a conditional write.

    The key is claimed first. If the claim already exists, this is a repeat
    (a retry, a duplicate delivery or a replay) and nothing happens. If the
    action fails, the claim is removed so the retry can do it.

    Returns True if the action ran, False if it was a repeat.
    """
    import time

    from botocore.exceptions import ClientError

    try:
        table.put_item(
            Item={"eventKey": key, "expiresAt": int(time.time()) + keep_days * 86400},
            ConditionExpression="attribute_not_exists(eventKey)",
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            log.info("repeat of %s ignored", key)
            return False
        raise
    try:
        action()
    except Exception:
        table.delete_item(Key={"eventKey": key})
        raise
    return True
