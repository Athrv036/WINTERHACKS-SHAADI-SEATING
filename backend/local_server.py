"""Run from backend with uvicorn local_server:app."""

import os
from threading import RLock
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field

if __package__:
    from .agent.constraint_agent import explain_rebalance_diff, parse_constraints
    from .solver import generate_seed_data, get_chaos_scenarios, solve, validate_event
else:
    from agent.constraint_agent import explain_rebalance_diff, parse_constraints
    from solver import generate_seed_data, get_chaos_scenarios, solve, validate_event


app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"],
                   allow_methods=["GET", "POST"], allow_headers=["*"])
lock = RLock()
snapshots = []


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ParseRequest(Request):
    text: str = Field(min_length=1, max_length=2000)


class SolveRequest(Request):
    constraints: list[dict] = Field(default_factory=list)


class RebalanceRequest(Request):
    scenario: Literal["late_rsvp_bua", "heater_failure", "boss_vips", "custom"]
    new_guests: list[dict] = Field(default_factory=list)
    table_updates: list[dict] = Field(default_factory=list)
    new_constraints: list[dict] = Field(default_factory=list)


@app.get("/api/health")
def health():
    requested = os.getenv("USE_DYNAMODB", "false").lower() == "true"
    return {"status": "degraded" if requested else "ok", "mode": "local",
            "dynamodb_connected": False}


@app.post("/api/event/init")
def initialize():
    with lock:
        tables, guests, constraints = generate_seed_data()
        snapshots[:] = [((tables, guests, constraints), {})]
        return {"snapshot_version": 0, "tables": tables, "guests": guests,
                "constraints": [rule.to_dict() for rule in constraints]}


def current():
    if not snapshots:
        raise HTTPException(409, "Initialize the event first")
    return snapshots[-1]


@app.post("/api/constraints/parse")
def parse(request: ParseRequest):
    with lock:
        (_, guests, _), _assignments = current()
    try:
        return parse_constraints(request.text, guests)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


def save_plan(tables, guests, constraints, previous=None):
    try:
        event = validate_event(tables, guests, constraints)
        result = solve(*event, mode="initial" if previous is None else "rebalance",
                       previous_assignments=previous, snapshot_version=len(snapshots))
        response = result.to_dict()
        response["rebalance_diff"] = explain_rebalance_diff(response["rebalance_diff"])
    except (TypeError, ValueError) as error:
        raise HTTPException(422, str(error)) from error
    snapshots.append((event, result.assignments))
    return response


@app.post("/api/seating/solve")
def initial(request: SolveRequest = SolveRequest()):
    with lock:
        (tables, guests, constraints), _ = current()
        if len(snapshots) != 1:
            raise HTTPException(409, "Rebalance or reset the solved event")
        return save_plan(tables, guests, (*constraints, *request.constraints))


@app.post("/api/seating/rebalance")
def rebalance(request: RebalanceRequest):
    with lock:
        event, previous = current()
        if not previous:
            raise HTTPException(409, "Solve the event first")
        if request.scenario != "custom":
            event = get_chaos_scenarios()[request.scenario].apply(*event)
        tables, guests, constraints = event
        updated = {table.table_id: table.to_dict() for table in tables}
        for patch in request.table_updates:
            table_id = patch.get("table_id")
            if not isinstance(table_id, str) or table_id not in updated:
                raise HTTPException(422, "Unknown table_id")
            updated[table_id].update(patch)
        return save_plan(updated.values(), (*guests, *request.new_guests),
                         (*constraints, *request.new_constraints), previous)
