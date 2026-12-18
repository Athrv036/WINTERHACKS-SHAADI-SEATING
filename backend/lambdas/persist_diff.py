"""Publish immutable snapshots with an atomic compare-and-swap on the active wedding."""

import json
import os
from uuid import uuid4

import boto3
from botocore.exceptions import ClientError


HEAD = {"PK": {"S": "EVENT#ACTIVE"}, "SK": {"S": "HEAD"}}


def table_name():
    return os.environ.get("TABLE_NAME", "ShaadiSeatingTable")


def read(key):
    return boto3.client("dynamodb").get_item(
        TableName=table_name(), Key=key, ConsistentRead=True
    ).get("Item")


def latest():
    head = read(HEAD)
    if not head:
        raise ValueError("Initialize the wedding first")
    pointer = head["pointer"]["S"]
    event_id, version = pointer.split(":")
    snapshot = read({"PK": {"S": "EVENT#" + event_id}, "SK": {"S": "SNAPSHOT#" + version}})
    return pointer, json.loads(snapshot["payload"]["S"])


def publish(data, previous=None):
    version = data["snapshot_version"]
    event_id = previous.split(":")[0] if previous else uuid4().hex
    pointer = f"{event_id}:{version}"
    snapshot = {
        "PK": {"S": "EVENT#" + event_id},
        "SK": {"S": f"SNAPSHOT#{version}"},
        "payload": {"S": json.dumps(data, separators=(",", ":"))},
    }
    head = {"TableName": table_name(), "Item": {**HEAD, "pointer": {"S": pointer}}}
    if previous:
        head.update(ConditionExpression="#ref = :old", ExpressionAttributeNames={"#ref": "pointer"},
                    ExpressionAttributeValues={":old": {"S": previous}})
    boto3.client("dynamodb").transact_write_items(TransactItems=[
        {"Put": {"TableName": table_name(), "Item": snapshot,
                 "ConditionExpression": "attribute_not_exists(PK)"}},
        {"Put": head},
    ])


def handler(event, context):
    if "error" in event:
        return event
    result = event["result"]
    # The solver already computes the diff against the exact input snapshot.
    try:
        publish({**event["wedding"], **result}, event["previous"])
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "TransactionCanceledException":
            raise
        _, current = latest()
        if current.get("execution_arn") == result["execution_arn"]:
            return result
        return {"error": "Wedding changed during solve. Refresh the plan.", "status": 409}
    return result
