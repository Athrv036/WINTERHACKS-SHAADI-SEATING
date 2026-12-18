"""Request-local Strands tools shared by hosted models and offline parsing."""

from contextvars import ContextVar
from difflib import SequenceMatcher
import logging
import os
import re
from uuid import NAMESPACE_URL, uuid5

from strands import Agent, tool

if __package__ == "backend.agent":
    from ..solver import Constraint
else:
    from solver import Constraint


_session = ContextVar("constraint_session")


def _record(name, inputs, output):
    state = _session.get()
    state["trace"].append(dict(tool=name, inputs=inputs, outputs=output, mode=state["mode"]))
    return output


@tool
def lookup_guests(name_query: str) -> list:
    """Find active wedding guests by full name, nickname or guest ID."""
    query = name_query.strip().lower()
    matches = []
    for guest in _session.get()["guests"]:
        name = guest.name.lower()
        words = re.findall(r"\w+", name)
        if query in (name, guest.guest_id.lower()):
            score = 1
        elif query in words:
            score = .99
        else:
            score = SequenceMatcher(None, query, name).ratio()
        if score >= .76:
            matches.append((score, guest))
    result = [dict(guest_id=g.guest_id, name=g.name, score=round(score, 3))
              for score, g in sorted(matches, key=lambda item: -item[0])[:5]]
    return _record("lookup_guests", {"name_query": name_query}, result)


@tool
def validate_constraint(constraint_json: dict) -> dict:
    """Validate a Section 4 constraint against active guests and return its canonical JSON."""
    state = _session.get()
    data = dict(constraint_json)
    sequence = sum(entry["tool"] == "validate_constraint" for entry in state["trace"])
    data["constraint_id"] = "USER_" + uuid5(NAMESPACE_URL, f"{state['text']}:{sequence}").hex
    data.setdefault("reason", state["text"])
    constraint = Constraint.from_dict(data)
    if not set(constraint.guest_ids) <= {guest.guest_id for guest in state["guests"]}:
        raise ValueError("Constraint references an unknown guest")
    return _record("validate_constraint", {"constraint_json": constraint_json}, constraint.to_dict())


def _offline(text):
    state = _session.get()
    state["mode"] = "fallback"
    lower = text.lower()
    ids = []
    aliases = {"dadi", "taiji", "bua", "phupha", "ramesh", "suresh"}
    names = aliases | {guest.name.lower() for guest in state["guests"]}
    pattern = r"\b(?:" + "|".join(map(re.escape, sorted(names, key=len, reverse=True))) + r"|g\d+|\w+ uncle)\b"
    for match in re.finditer(pattern, lower):
        matches = lookup_guests(text[match.start():match.end()])
        if not matches or len(matches) > 1 and matches[0]["score"] == matches[1]["score"]:
            raise ValueError(f"Unknown or ambiguous guest: {match.group()}")
        ids.append(matches[0]["guest_id"])
    if not ids:
        raise ValueError("Include an active guest's full name, nickname or ID")
    rules = []
    if re.search(r"\b(away|apart|separate|door|dur|doori|alag|not together)\b", lower):
        distance = re.search(r"\d+", re.sub(r"g\d+", "", lower))
        rules.append(dict(type="SEPARATE_GUESTS", min_table_distance=int(distance.group()) if distance else 3))
    elif re.search(r"together|saath|sath|same table", lower):
        rules.append(dict(type="KEEP_TOGETHER"))
    if re.search(r"heater|warm|garam|garm|thand", lower):
        rules.append(dict(type="REQUIRE_WARM_ZONE"))
    if re.search(r"wheel\s*chair", lower):
        rules.append(dict(type="REQUIRE_WHEELCHAIR"))
    for keyword, zone in (("dj", "near_dj"), ("stage", "near_stage"), ("quiet|shaant", "prefers_quiet")):
        if re.search(keyword, lower):
            rules.append(dict(type="PREFER_ZONE", severity="SOFT", zone=zone))
    if not rules:
        raise ValueError("Specify a seating preference or separation")
    for rule in rules:
        rule.setdefault("severity", "HARD")
        validate_constraint(dict(rule, guest_ids=ids))


def _model(provider):
    if provider == "gemini" and os.getenv("GEMINI_API_KEY"):
        from strands.models.gemini import GeminiModel
        return GeminiModel(client_args={"api_key": os.environ["GEMINI_API_KEY"]},
                           model_id=os.getenv("GEMINI_MODEL_ID", "gemini-2.5-flash"))
    if provider == "bedrock":
        import boto3
        from strands.models import BedrockModel
        session = boto3.Session()
        if session.get_credentials():
            return BedrockModel(boto_session=session, region_name=session.region_name or "ap-south-1",
                                model_id=os.getenv("BEDROCK_MODEL_ID", "amazon.nova-lite-v1:0"))


def parse_constraints(text, guests):
    provider = os.getenv("LLM_PROVIDER", "fallback").lower()
    state = dict(text=text, guests=guests, trace=[], mode=provider)
    token = _session.set(state)
    try:
        try:
            model = _model(provider)
            if model is not None:
                agent = Agent(model=model, tools=[lookup_guests, validate_constraint], callback_handler=None,
                              system_prompt=(
                                  "Resolve each named guest with lookup_guests. Call validate_constraint for "
                                  "each rule with guest_ids, reason, severity HARD and type SEPARATE_GUESTS "
                                  "(min_table_distance default 3), KEEP_TOGETHER, REQUIRE_WHEELCHAIR or "
                                  "REQUIRE_WARM_ZONE. For PREFER_ZONE use SOFT and zone near_stage, near_dj "
                                  "or prefers_quiet. Stop after validation. Never invent IDs."))
                agent(text)
        except Exception:
            logging.exception("Hosted parser unavailable, using offline rules")
            state["trace"].clear()
        if {entry["tool"] for entry in state["trace"]} != {"lookup_guests", "validate_constraint"}:
            state["trace"].clear()
            _offline(text)
        return {"constraints": [entry["outputs"] for entry in state["trace"]
                                if entry["tool"] == "validate_constraint"],
                "agent_trace": state["trace"]}
    finally:
        _session.reset(token)


def explain_rebalance_diff(diff):
    """Return a copy with a short planner note for each arrival and relocation."""
    return {key: [dict(entry, reason=entry["reason"].split(". ")[0].rstrip(".") + ".")
                  for entry in entries] for key, entries in diff.items()}
