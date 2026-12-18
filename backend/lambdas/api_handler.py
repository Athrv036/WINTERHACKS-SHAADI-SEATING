"""API Gateway HTTP API v2 entry point."""

import base64
import json
import logging
import os

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from solver import Guest, generate_seed_data
from .parse_constraints import serialize
from .persist_diff import HEAD, latest, publish, read


def response(status, data):
    return {"statusCode": status, "headers": {
        "Content-Type": "application/json", "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Headers": "content-type",
        "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
    }, "body": json.dumps(data) if status != 204 else ""}


def dispatch(route, body):
    if route == "GET /api/health":
        read(HEAD)
        return response(200, {"status": "ok", "mode": "aws", "dynamodb_connected": True})
    if route == "POST /api/event/init":
        wedding = {"snapshot_version": 0, **serialize(*generate_seed_data())}
        publish(wedding)
        return response(200, wedding)
    if route == "POST /api/constraints/parse":
        from agent.constraint_agent import parse_constraints

        text = body.get("text")
        if not isinstance(text, str) or not 1 <= len(text.strip()) <= 2000:
            raise ValueError("Provide a seating request of 1 to 2000 characters")
        _, snapshot = latest()
        return response(200, parse_constraints(text, [Guest.from_dict(g) for g in snapshot["guests"]]))

    modes = {"POST /api/seating/solve": "initial", "POST /api/seating/rebalance": "rebalance"}
    if route not in modes:
        return response(404, {"detail": "Unknown route"})
    request = json.dumps({"mode": modes[route], "body": body})
    if len(request.encode()) > 48000:
        return response(413, {"detail": "Seating update exceeds the workflow input budget"})
    execution = boto3.client("stepfunctions").start_sync_execution(
        stateMachineArn=os.environ["STATE_MACHINE_ARN"], input=request)
    if execution["status"] != "SUCCEEDED":
        return response(502, {"detail": "Seating workflow failed", "execution_arn": execution["executionArn"]})
    result = json.loads(execution["output"])
    if "error" in result:
        return response(result["status"], {"detail": result["error"]})
    return response(200, result)


def handler(event, context):
    http = event["requestContext"]["http"]
    if http["method"] == "OPTIONS":
        return response(204, None)
    route = http["method"] + " " + http["path"]
    try:
        raw = event.get("body") or "{}"
        if event.get("isBase64Encoded"):
            raw = base64.b64decode(raw, validate=True)
        body = json.loads(raw)
        if not isinstance(body, dict):
            raise ValueError("Expected a JSON object")
        return dispatch(route, body)
    except ValueError as exc:
        return response(422, {"detail": str(exc)})
    except (ClientError, BotoCoreError):
        logging.exception("AWS request failed")
        if route == "GET /api/health":
            return response(503, {"status": "degraded", "mode": "aws", "dynamodb_connected": False})
        return response(503, {"detail": "AWS service unavailable"})
