"""Run the pure Python solver without network access."""

from solver.engine import solve


def handler(event, context):
    if "error" in event:
        return event
    try:
        result = solve(**event["wedding"], mode=event["mode"],
                       previous_assignments=event["previous_assignments"],
                       snapshot_version=event["snapshot_version"],
                       execution_arn=event["execution_arn"])
    except ValueError as exc:
        return {"error": str(exc), "status": 422}
    return {"previous": event["previous"], "wedding": event["wedding"], "result": result.to_dict()}
