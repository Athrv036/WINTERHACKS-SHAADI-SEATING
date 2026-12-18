"""Load the current snapshot and normalize all solver inputs."""

from solver import get_chaos_scenarios, validate_event
from .persist_diff import latest


def serialize(tables, guests, constraints):
    return {"tables": [t.to_dict() for t in tables], "guests": [g.to_dict() for g in guests],
            "constraints": [c.to_dict() for c in constraints]}


def prepare(request):
    pointer, snapshot = latest()
    version = snapshot["snapshot_version"]
    mode = request["mode"]
    body = request["body"]
    if (mode == "initial") != (version == 0):
        return {"error": "Solve once after initialization, then use rebalance.", "status": 409}

    wedding = validate_event(snapshot["tables"], snapshot["guests"], snapshot["constraints"])
    if mode == "rebalance":
        scenario = body.get("scenario")
        if scenario != "custom":
            preset = get_chaos_scenarios().get(scenario)
            if not preset:
                raise ValueError("Unknown rebalance scenario")
            wedding = preset.apply(*wedding)
        tables, guests, rules = wedding
        updated = {table.table_id: table.to_dict() for table in tables}
        for patch in body.get("table_updates", []):
            if not isinstance(patch, dict) or patch.get("table_id") not in updated:
                raise ValueError("Unknown table update")
            updated[patch["table_id"]].update(patch)
        wedding = validate_event(updated.values(), (*guests, *body.get("new_guests", [])),
                                 (*rules, *body.get("new_constraints", [])))
    else:
        tables, guests, rules = wedding
        wedding = validate_event(tables, guests, (*rules, *body.get("constraints", [])))
    return {"mode": mode, "previous": pointer, "snapshot_version": version + 1,
            "previous_assignments": snapshot.get("assignments"), "wedding": serialize(*wedding)}


def handler(event, context):
    try:
        return {**prepare(event["request"]), "execution_arn": event["execution_arn"]}
    except (TypeError, ValueError) as exc:
        return {"error": str(exc), "status": 422}
