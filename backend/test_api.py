"""Offline Phase 2 workflow verification."""

import json
import os
from unittest.mock import patch

from fastapi.testclient import TestClient

from local_server import app
from solver import SolverResult


def test_workflow():
    with patch.dict(os.environ, LLM_PROVIDER="fallback", USE_DYNAMODB="false"), TestClient(app) as client:
        def post(path, **body):
            response = client.post("/api/" + path, json=body)
            assert response.status_code == 200, response.text
            return response.json()

        assert client.get("/api/health").json()["mode"] == "local"
        event = post("event/init")
        assert event["snapshot_version"] == 0 and len(event["guests"]) == 400
        parsed = post("constraints/parse", text="Ramesh Uncle aur Suresh Uncle ko 3 tables door rakho")
        print("agent_trace", json.dumps(parsed["agent_trace"], indent=2))
        assert [call["tool"] for call in parsed["agent_trace"]] == [
            "lookup_guests", "lookup_guests", "validate_constraint"]
        assert parsed["constraints"][0]["guest_ids"] == ["G014", "G029"]
        assert parsed == post("constraints/parse", text="Ramesh Uncle aur Suresh Uncle ko 3 tables door rakho")
        with patch.dict(os.environ, LLM_PROVIDER="gemini", GEMINI_API_KEY=""):
            dadi = post("constraints/parse", text="Seat Dadi near a heater")
            assert dadi["constraints"][0]["guest_ids"] == ["G001"]
            assert dadi["agent_trace"][0]["mode"] == "fallback"
        assert all(call["mode"] == "fallback" for call in parsed["agent_trace"])
        initial = post("seating/solve", constraints=parsed["constraints"])
        SolverResult.from_dict(initial)
        print("initial", initial["metrics"])
        assert initial["snapshot_version"] == 1 and len(initial["assignments"]) == 400
        assert initial["metrics"]["hard_violations"] == 0
        for scenario, count in (("late_rsvp_bua", 408), ("heater_failure", 400),
                                ("boss_vips", 406), ("custom", 400)):
            if scenario != "late_rsvp_bua":
                post("event/init")
                post("seating/solve")
            changes = {"table_updates": [{"table_id": "T41", "capacity": 11}]} if scenario == "custom" else {}
            result = post("seating/rebalance", scenario=scenario, **changes)
            SolverResult.from_dict(result)
            print(scenario, result["metrics"])
            assert result["snapshot_version"] == 2 and len(result["assignments"]) == count
            assert result["metrics"]["hard_violations"] == 0
            diff = result["rebalance_diff"]
            assert len(diff["added_guests"]) == count - 400
            assert all(entry["reason"] for group in diff.values() for entry in group)
            if scenario == "late_rsvp_bua":
                assert result["metrics"]["stability_pct"] >= 98
                assert post("constraints/parse", text="Bua ko heater ke paas")["constraints"][0]["guest_ids"] == ["G401"]


if __name__ == "__main__":
    test_workflow()
