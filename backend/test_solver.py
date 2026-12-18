"""Run with python backend/test_solver.py to verify the wedding and chaos fixtures."""

from collections import Counter, defaultdict
from itertools import combinations
import json
from time import perf_counter

from solver import SolverResult, generate_seed_data, get_chaos_scenarios, solve
from solver.models import DOOR_DRAUGHT, HEATER_WARM, INDOOR_NEUTRAL


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def verify_plan(label, data, result, expected_count, previous=None):
    tables, guests, constraints = data
    assignments = result.assignments
    table_map = {table.table_id: table for table in tables}
    guest_map = {guest.guest_id: guest for guest in guests}
    require(len(assignments) == expected_count and assignments.keys() == guest_map.keys(),
            f"{label}: expected exactly {expected_count} seated guests")
    require(set(assignments.values()) <= table_map.keys(), f"{label}: unknown assigned table")
    require(result.metrics.total_guests == expected_count, f"{label}: incorrect guest count metric")
    wheelchairs = {guest.guest_id for guest in guests if guest.needs_wheelchair}
    warmth = {guest.guest_id for guest in guests if guest.age_group == "ELDERLY" or guest.cold_sensitive}
    hard_warmth = warmth.copy()
    for constraint in constraints:
        ids = constraint.guest_ids
        if constraint.type == "REQUIRE_WHEELCHAIR":
            wheelchairs.update(ids)
        if constraint.type == "REQUIRE_WARM_ZONE":
            warmth.update(ids)
            if constraint.severity == "HARD":
                hard_warmth.update(ids)
        if constraint.type == "KEEP_TOGETHER" and constraint.severity == "HARD":
            require(len({assignments[guest_id] for guest_id in ids}) == 1,
                    f"{label}: broken keep-together constraint {constraint.constraint_id}")
        if constraint.type == "SEPARATE_GUESTS":
            for first, second in combinations(ids, 2):
                left, right = table_map[assignments[first]], table_map[assignments[second]]
                distance_squared = (left.row - right.row) ** 2 + (left.col - right.col) ** 2
                require(distance_squared >= constraint.min_table_distance ** 2,
                        f"{label}: broken separation constraint {constraint.constraint_id}")

    seats = defaultdict(set)
    for guest_id, table_id in assignments.items():
        seats[table_id].add(guest_id)
    require({summary.table_id for summary in result.table_summaries} == table_map.keys(),
            f"{label}: missing table summaries")
    for summary in result.table_summaries:
        table = table_map[summary.table_id]
        occupants = seats[table.table_id]
        accessible = len(occupants & wheelchairs)
        require(len(occupants) <= table.capacity, f"{label}: over capacity at {table.table_id}")
        require(accessible <= table.wheelchair_slots, f"{label}: wheelchair overflow at {table.table_id}")
        require(set(summary.guest_ids) == occupants and summary.wheelchair_slots_used == accessible,
                f"{label}: incorrect table summary for {table.table_id}")
    require(all(table_map[assignments[guest_id]].thermal_zone != DOOR_DRAUGHT for guest_id in hard_warmth),
            f"{label}: guest with a warmth requirement seated in a draught")
    require(result.metrics.hard_violations == 0, f"{label}: solver reported hard violations")

    heated = sum(table_map[assignments[guest_id]].thermal_zone == HEATER_WARM for guest_id in warmth)
    warm_pct = round(100 * heated / len(warmth), 2)
    families = defaultdict(list)
    for guest in guests:
        families[guest.family_group].append(assignments[guest.guest_id])
    households = [family for family in families.values() if len(family) > 1]
    together = sum(len(set(family)) == 1 for family in households)
    cohesion_pct = round(100 * together / len(households), 2)
    require(warm_pct == result.metrics.warm_zone_satisfaction_pct and warm_pct >= 90,
            f"{label}: warm-zone satisfaction {warm_pct}%")
    require(cohesion_pct == result.metrics.family_cohesion_pct and cohesion_pct >= 80,
            f"{label}: whole-family cohesion {cohesion_pct}%")

    added, moved = set(), set()
    if previous is not None:
        added = assignments.keys() - previous.keys()
        moved = {guest_id for guest_id in assignments.keys() & previous.keys()
                 if assignments[guest_id] != previous[guest_id]}
        stability = round(100 * (len(previous) - len(moved)) / len(previous), 2)
        require(result.metrics.stability_pct == stability, f"{label}: incorrect seating stability")
    diff = result.rebalance_diff
    require(Counter(entry.guest_id for entry in diff.added_guests) == Counter(added),
            f"{label}: incorrect added guest diff")
    require(Counter(entry.guest_id for entry in diff.moved_guests) == Counter(moved),
            f"{label}: incorrect moved guest diff")
    require(result.metrics.guests_moved_count == len(moved), f"{label}: incorrect moved guest metric")
    for entry in (*diff.added_guests, *diff.moved_guests):
        require(entry.to_table == assignments[entry.guest_id] and len(entry.reason.split()) >= 5,
                f"{label}: incomplete diff for {entry.guest_id}")
    for entry in diff.moved_guests:
        require(entry.from_table == previous[entry.guest_id], f"{label}: incorrect diff source")
    payload = json.loads(json.dumps(result.to_dict()))
    require(SolverResult.from_dict(payload) == result, f"{label}: solver output failed JSON round-trip")


def report(label, result, elapsed):
    metrics = result.metrics
    print(f"PASS {label:16} {metrics.total_guests} seated | {metrics.hard_violations} hard violations | "
          f"{elapsed:.3f}s | {metrics.warm_zone_satisfaction_pct:.2f}% heated | "
          f"{metrics.family_cohesion_pct:.2f}% whole families | "
          f"{metrics.guests_moved_count} moved | {metrics.stability_pct:.2f}% stable")


def main():
    data = generate_seed_data()
    tables, _, constraints = data
    require(len(tables) == 41 and sum(table.capacity for table in tables) == 410, "Invalid hall capacity")
    require(Counter(table.thermal_zone for table in tables) ==
            {HEATER_WARM: 12, INDOOR_NEUTRAL: 18, DOOR_DRAUGHT: 11}, "Invalid thermal distribution")
    require(4 <= len(constraints) <= 5, "Expected four or five default constraints")
    require(data == generate_seed_data(), "Seed data is not deterministic")

    start = perf_counter()
    initial = solve(*data)
    elapsed = perf_counter() - start
    verify_plan("initial", data, initial, 400)
    require(elapsed < 1.2, f"Initial solve took {elapsed:.3f}s, expected under 1.2s")
    report("initial", initial, elapsed)

    scenarios = get_chaos_scenarios()
    for label, expected_count in (("late_rsvp_bua", 408), ("heater_failure", 400), ("boss_vips", 406)):
        event = scenarios[label].apply(*data)
        start = perf_counter()
        result = solve(*event, mode="rebalance", previous_assignments=initial.assignments)
        elapsed = perf_counter() - start
        verify_plan(label, event, result, expected_count, initial.assignments)
        if label == "late_rsvp_bua":
            require(result.metrics.guests_moved_count <= 8 and result.metrics.stability_pct >= 98,
                    "Late RSVP moved more than eight existing guests")
            require(elapsed < 1.5, f"Late RSVP took {elapsed:.3f}s, expected under 1.5s")
        if label == "heater_failure":
            failed = {table.table_id for table in event[0] if table.thermal_zone == DOOR_DRAUGHT
                      and not table.near_exit_draught}
            require(failed == {"T03", "T04"}, "Unexpected failed heaters")
        if label == "boss_vips":
            event_tables = {table.table_id: table for table in event[0]}
            vip_tables = [event_tables[entry.to_table] for entry in result.rebalance_diff.added_guests]
            require(all(table.thermal_zone == HEATER_WARM and table.near_stage for table in vip_tables),
                    "VIP family needed heated stage-side seats")
        report(label, result, elapsed)
    print("All Phase 1 and Phase 1.5 acceptance checks passed.")


if __name__ == "__main__":
    main()
