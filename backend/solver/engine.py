"""Constraint-first seating with incremental simulated annealing."""

from collections import Counter, defaultdict
from itertools import combinations
from math import exp
import random
from time import perf_counter

from .models import (
    AddedGuest, DOOR_DRAUGHT, HEATER_WARM, Metrics, MovedGuest, RebalanceDiff,
    SolverResult, TableSummary, validate_event,
)


FAMILY_SPLIT_COST = 180


class SeatingError(ValueError):
    """The solver could not construct a feasible seating plan."""


def _matches_zone(table, zone):
    if zone == "prefers_quiet":
        return not table.near_dj
    if zone in ("near_stage", "near_dj"):
        return getattr(table, zone)
    return table.thermal_zone == zone


class _Plan:
    def __init__(self, tables, guests, constraints, previous):
        self.tables = {table.table_id: table for table in tables}
        self.guests = {guest.guest_id: guest for guest in guests}
        self.previous = previous
        self.churn = {guest.guest_id: 600 if guest.vip_tier == 1 or guest.age_group == "ELDERLY" else 350
                      for guest in guests}
        self.assignments = {}
        self.occupants = {table_id: {} for table_id in self.tables}
        self.wheelchair_counts = Counter()
        self.side_counts = {table_id: Counter() for table_id in self.tables}
        self.family_counts = defaultdict(Counter)
        self.families = defaultdict(list)
        self.family = {}
        self.wheelchair = {guest.guest_id for guest in guests if guest.needs_wheelchair}
        self.warmth = {guest.guest_id for guest in guests if guest.needs_warmth}
        self.hard_warmth = self.warmth.copy()
        self.separations = defaultdict(dict)
        self.soft_groups = defaultdict(list)
        unary = defaultdict(list)
        units = {guest_id: (guest_id,) for guest_id in self.guests}
        for constraint in constraints:
            ids = constraint.guest_ids
            if constraint.type == "REQUIRE_WHEELCHAIR":
                self.wheelchair.update(ids)
            elif constraint.type == "SEPARATE_GUESTS":
                for first, second in combinations(ids, 2):
                    distance = max(constraint.min_table_distance,
                                   self.separations[first].get(second, 0))
                    self.separations[first][second] = distance
                    self.separations[second][first] = distance
            elif constraint.type == "KEEP_TOGETHER":
                if constraint.severity == "HARD":
                    merged = tuple(dict.fromkeys(member for guest_id in ids for member in units[guest_id]))
                    units.update(dict.fromkeys(merged, merged))
                else:
                    for guest_id in ids:
                        self.soft_groups[guest_id].append(ids)
            else:
                if constraint.type == "REQUIRE_WARM_ZONE":
                    self.warmth.update(ids)
                    if constraint.severity == "HARD":
                        self.hard_warmth.update(ids)
                for guest_id in ids:
                    unary[guest_id].append(constraint)
        self.unit_for = units
        self.units = tuple(dict.fromkeys(units.values()))
        self.distances = {
            left.table_id: {right.table_id: (left.row - right.row) ** 2 + (left.col - right.col) ** 2
                            for right in tables}
            for left in tables
        }
        self.cost = {}
        for guest in guests:
            guest_id = guest.guest_id
            self.families[guest.family_group].append(guest_id)
            self.family[guest_id] = guest.family_group
            prior = previous.get(guest_id)
            by_table = {None: (0, 0)}
            for table in tables:
                zone = table.thermal_zone
                hard = int(guest_id in self.hard_warmth and zone == DOOR_DRAUGHT)
                soft = (180 if guest.vip_tier == 1 else 120) * (
                    guest.needs_warmth and zone != HEATER_WARM)
                soft += 80 * (guest.prefers_quiet and table.near_dj)
                soft += 25 * (guest.prefers_dj and not table.near_dj)
                soft += 40 * (guest.vip_tier == 1 and not table.near_stage)
                soft += 25 * (guest_id in self.wheelchair and zone != HEATER_WARM)
                soft += self.churn[guest_id] * (prior is not None and prior != table.table_id)
                for constraint in unary[guest_id]:
                    if constraint.type == "REQUIRE_WARM_ZONE" and zone != HEATER_WARM:
                        soft += 120 if zone != DOOR_DRAUGHT else 240
                    if constraint.type == "PREFER_ZONE" and not _matches_zone(table, constraint.zone):
                        soft += 80
                by_table[table.table_id] = (hard, soft)
            self.cost[guest_id] = by_table

    def priority(self, unit):
        return (
            -sum(guest_id in self.wheelchair for guest_id in unit),
            -sum(guest_id in self.warmth for guest_id in unit),
            -sum(self.guests[guest_id].vip_tier == 1 for guest_id in unit),
            -sum(bool(self.separations[guest_id]) for guest_id in unit),
            -len(unit),
        )

    def delta(self, changes):
        """Score only touched guests, tables, families and explicit constraints."""
        hard = soft = 0
        table_changes = defaultdict(lambda: [0, 0, 0, 0])
        family_changes = defaultdict(Counter)
        soft_groups = set()
        for guest_id, target in changes.items():
            source = self.assignments.get(guest_id)
            old_hard, old_soft = self.cost[guest_id][source]
            new_hard, new_soft = self.cost[guest_id][target]
            hard += new_hard - old_hard
            soft += new_soft - old_soft
            side = 2 if self.guests[guest_id].side == "BRIDE" else 3
            wheelchair = guest_id in self.wheelchair
            for table, direction in ((source, -1), (target, 1)):
                if table is not None:
                    counts = table_changes[table]
                    counts[0] += direction
                    counts[1] += direction * wheelchair
                    counts[side] += direction
                    family_changes[self.family[guest_id]][table] += direction
            for other, distance in self.separations[guest_id].items():
                if other in changes and other < guest_id:
                    continue
                old_other = self.assignments.get(other)
                new_other = changes.get(other, old_other)
                radius = distance ** 2
                hard += int(target is not None and new_other is not None and
                            self.distances[target][new_other] < radius)
                hard -= int(source is not None and old_other is not None and
                            self.distances[source][old_other] < radius)
            soft_groups.update(self.soft_groups[guest_id])

        for table_id, (seats, wheelchair, bride, groom) in table_changes.items():
            table = self.tables[table_id]
            used = len(self.occupants[table_id])
            accessible = self.wheelchair_counts[table_id]
            hard += max(0, used + seats - table.capacity) - max(0, used - table.capacity)
            hard += (max(0, accessible + wheelchair - table.wheelchair_slots) -
                     max(0, accessible - table.wheelchair_slots))
            sides = self.side_counts[table_id]
            mixed = sides["BRIDE"] > 0 and sides["GROOM"] > 0
            new_mixed = sides["BRIDE"] + bride > 0 and sides["GROOM"] + groom > 0
            soft += 10 * (new_mixed - mixed)
        for family, deltas in family_changes.items():
            counts = self.family_counts[family]
            occupied = sum(count > 0 for count in counts.values())
            updated = occupied + sum((counts[table] + change > 0) - (counts[table] > 0)
                                     for table, change in deltas.items())
            soft += FAMILY_SPLIT_COST * (max(0, updated - 1) - max(0, occupied - 1))
        for group in soft_groups:
            before = {self.assignments.get(guest_id) for guest_id in group} - {None}
            after = {changes.get(guest_id, self.assignments.get(guest_id)) for guest_id in group} - {None}
            soft += 180 * (max(0, len(after) - 1) - max(0, len(before) - 1))
        return hard, soft

    def apply(self, changes):
        for guest_id, target in changes.items():
            source = self.assignments.pop(guest_id, None)
            family = self.family[guest_id]
            side = self.guests[guest_id].side
            wheelchair = guest_id in self.wheelchair
            if source is not None:
                del self.occupants[source][guest_id]
                self.family_counts[family][source] -= 1
                self.side_counts[source][side] -= 1
                self.wheelchair_counts[source] -= wheelchair
            if target is not None:
                self.assignments[guest_id] = target
                self.occupants[target][guest_id] = None
                self.family_counts[family][target] += 1
                self.side_counts[target][side] += 1
                self.wheelchair_counts[target] += wheelchair

    def direct_placement(self, unit):
        best = None
        for table, occupants in self.occupants.items():
            free = self.tables[table].capacity - len(occupants)
            if len(unit) > free:
                continue
            changes = dict.fromkeys(unit, table)
            hard, soft = self.delta(changes)
            if hard == 0 and (best is None or (soft, free) < best[0]):
                best = ((soft, free), changes)
        return best

    def insert(self, unit, consider_displacement=False):
        best = self.direct_placement(unit)
        if consider_displacement or best is None:
            # Search the most promising occupied targets first. If direct insertion
            # fails, search every target for a feasible one-block displacement.
            targets = sorted(self.tables, key=lambda table: self.delta(dict.fromkeys(unit, table))[1])
            if best is not None:
                targets = targets[:5]
            for table in targets:
                incoming = dict.fromkeys(unit, table)
                if best is not None and self.delta(incoming)[0] == 0:
                    continue
                residents = dict.fromkeys(self.unit_for[guest_id] for guest_id in self.occupants[table])
                for resident in residents:
                    for destination, occupants in self.occupants.items():
                        if destination == table or len(occupants) + len(resident) > self.tables[destination].capacity:
                            continue
                        changes = {**incoming, **dict.fromkeys(resident, destination)}
                        hard, soft = self.delta(changes)
                        score = (soft, self.tables[table].capacity - len(self.occupants[table]))
                        if hard == 0 and (best is None or score < best[0]):
                            best = (score, changes)
        if best is None:
            raise SeatingError(f"No feasible insertion found for {', '.join(unit)}")
        self.apply(best[1])
        return set(best[1].values())

    def seed_initial(self):
        blocks = tuple(dict.fromkeys(
            tuple(dict.fromkeys(member for guest_id in family for member in self.unit_for[guest_id]))
            for family in self.families.values()
        ))
        for block in sorted(blocks, key=self.priority):
            remaining = tuple(guest_id for guest_id in block if guest_id not in self.assignments)
            if not remaining:
                continue
            best = self.direct_placement(remaining)
            if best is not None:
                self.apply(best[1])
            else:
                units = dict.fromkeys(self.unit_for[guest_id] for guest_id in remaining)
                for unit in sorted(units, key=self.priority):
                    self.insert(unit)

    def seed_rebalance(self):
        baseline = {}
        for unit in self.units:
            prior = self.previous.get(unit[0])
            if prior in self.tables and all(self.previous.get(guest_id) == prior for guest_id in unit):
                baseline.update(dict.fromkeys(unit, prior))
        hard, _ = self.delta(baseline)
        self.apply(baseline)
        touched = set()
        assigned_units = [unit for unit in self.units if unit[0] in baseline]
        while hard:
            best = None
            for unit in assigned_units:
                changes = dict.fromkeys(unit)
                improvement, soft = self.delta(changes)
                if improvement < 0:
                    churn = sum(self.churn[guest_id] for guest_id in unit)
                    score = (improvement, churn, soft)
                    if best is None or score < best[0]:
                        best = (score, unit)
            if best is None:
                raise SeatingError("Unable to repair hard conflicts in the previous seating")
            (improvement, _, _), unit = best
            touched.add(self.assignments[unit[0]])
            self.apply(dict.fromkeys(unit))
            assigned_units.remove(unit)
            hard += improvement
        pending = [unit for unit in self.units if unit[0] not in self.assignments]
        for unit in sorted(pending, key=self.priority):
            touched.update(self.insert(unit, consider_displacement=True))
        return touched

    def anneal(self, iterations, seed, touched):
        rng = random.Random(seed)
        table_ids = tuple(self.tables)
        multi_families = tuple(tuple(family) for family in self.families.values() if len(family) > 1)
        near_changes = tuple(
            table for table in table_ids if any(self.distances[table][other] <= 2 for other in touched)
        )
        best = self.assignments.copy()
        energy = best_energy = 0
        temperature = 120.0 if self.previous else 200.0
        cooling = (1 / temperature) ** (1 / iterations)
        for _ in range(iterations):
            temperature *= cooling
            move_type = rng.random()
            if move_type < 0.35 and multi_families:
                family = rng.choice(multi_families)
                counts = self.family_counts[self.family[family[0]]]
                target = max(counts, key=counts.get)
                split = [guest_id for guest_id in family if self.assignments[guest_id] != target]
                if not split:
                    continue
                unit = self.unit_for[rng.choice(split)]
            else:
                unit = rng.choice(self.units)
                target = rng.choice(near_changes if near_changes and rng.random() < 0.75 else table_ids)
            source = self.assignments[unit[0]]
            if source == target:
                continue
            changes = dict.fromkeys(unit, target)
            residents = tuple(self.occupants[target])
            if residents and (len(residents) + len(unit) > self.tables[target].capacity or move_type < 0.75):
                if move_type < 0.35 and multi_families:
                    outsiders = tuple(guest_id for guest_id in residents
                                      if self.family[guest_id] != self.family[unit[0]])
                    residents = outsiders or residents
                changes.update(dict.fromkeys(self.unit_for[rng.choice(residents)], source))
            hard, soft = self.delta(changes)
            if hard or (soft > 0 and rng.random() >= exp(-soft / temperature)):
                continue
            self.apply(changes)
            energy += soft
            if energy < best_energy:
                best = self.assignments.copy()
                best_energy = energy
        self.apply({guest_id: table for guest_id, table in best.items()
                    if table != self.assignments[guest_id]})


def _percentage(numerator, denominator):
    return round(100 * numerator / denominator, 2) if denominator else 100.0


def _destination_reason(plan, guest_id):
    target = plan.assignments[guest_id]
    table = plan.tables[target]
    guest = plan.guests[guest_id]
    details = []
    if guest_id in plan.wheelchair:
        details.append("has a wheelchair space")
    if guest_id in plan.warmth or guest_id in plan.wheelchair:
        if table.thermal_zone == HEATER_WARM:
            details.append("is heated")
        elif table.thermal_zone != DOOR_DRAUGHT:
            details.append("is away from the winter draught")
    if guest.vip_tier == 1 and table.near_stage:
        details.append("is near the stage")
    if plan.family_counts[guest.family_group][target] > 1:
        details.append("seats members of their family")
    if guest.prefers_dj and table.near_dj:
        details.append("is near the DJ")
    if len(details) > 1:
        return f"{target} " + ", ".join(details[:-1]) + f" and {details[-1]}"
    return f"{target} " + (details[0] if details else "has room for them")


def _result(plan, rebalance, version, execution_arn, start):
    assignments = dict(sorted(plan.assignments.items()))
    hard, _ = plan.delta(dict.fromkeys(assignments))
    if hard or assignments.keys() != plan.guests.keys() or any(
        len({assignments[guest_id] for guest_id in unit}) > 1 for unit in plan.units
    ):
        raise SeatingError("The final seating failed hard-constraint validation")
    added = []
    moved = []
    for guest_id, target in assignments.items() if rebalance else ():
        guest = plan.guests[guest_id]
        source = plan.previous.get(guest_id)
        destination = _destination_reason(plan, guest_id)
        if source is None:
            if plan.separations[guest_id]:
                names = ", ".join(plan.guests[other].name for other in plan.separations[guest_id])
                destination += f". This seating keeps them the required distance from {names}"
            added.append(AddedGuest(guest_id, guest.name, target,
                                    f"Seated {guest.name} at {target} because {destination}."))
        elif source != target:
            old_table = plan.tables.get(source)
            new_occupants = [other for other in plan.occupants.get(source, ()) if other not in plan.previous]
            warmed_occupants = [
                other for other in plan.occupants.get(source, ())
                if other in plan.warmth and plan.previous.get(other) != source
            ]
            if old_table is None:
                context = f"{source} is no longer available"
            elif old_table.thermal_zone == DOOR_DRAUGHT and guest_id in plan.warmth:
                context = f"{source} is now in the draught zone"
            elif new_occupants:
                names = ", ".join(plan.guests[other].name for other in new_occupants)
                context = f"the move made space at {source}, which now seats {names}"
            elif warmed_occupants and old_table.thermal_zone == HEATER_WARM:
                names = ", ".join(plan.guests[other].name for other in warmed_occupants)
                context = f"the move opened space at heated table {source} for {names}"
            elif any(plan.distances[source][assignments[other]] < distance ** 2
                     for other, distance in plan.separations[guest_id].items()):
                context = "the new table gives them the required separation"
            else:
                context = f"seating them at {target} opened space at {source} for the revised plan"
            moved.append(MovedGuest(guest_id, guest.name, source, target,
                                    f"Moved {guest.name} because {context}. {destination}."))

    families = [family for family, members in plan.families.items() if len(members) > 1]
    cohesion = _percentage(sum(sum(count > 0 for count in plan.family_counts[family].values()) == 1
                               for family in families), len(families))
    warm = _percentage(sum(plan.tables[assignments[guest_id]].thermal_zone == HEATER_WARM
                           for guest_id in plan.warmth), len(plan.warmth))
    preferences = []
    for guest_id, guest in plan.guests.items():
        table = plan.tables[assignments[guest_id]]
        if guest.prefers_quiet:
            preferences.append(not table.near_dj)
        if guest.prefers_dj:
            preferences.append(table.near_dj)
        if guest.vip_tier == 1:
            preferences.append(table.near_stage)
    comfort = round(0.55 * warm + 0.30 * cohesion + 0.15 * _percentage(sum(preferences), len(preferences)), 2)
    existing = len(plan.previous.keys() & assignments.keys())
    metrics = Metrics(len(assignments), 0, warm, cohesion, comfort, len(moved),
                      _percentage(existing - len(moved), existing))
    summaries = [
        TableSummary(table.table_id, table.capacity, table.thermal_zone,
                     sorted(plan.occupants[table.table_id]), table.wheelchair_slots,
                     plan.wheelchair_counts[table.table_id])
        for table in plan.tables.values()
    ]
    return SolverResult(version, execution_arn, round((perf_counter() - start) * 1000),
                        metrics, assignments, summaries, RebalanceDiff(added, moved))


def solve(tables, guests, constraints=(), *, mode="initial", previous_assignments=None,
          snapshot_version=None, execution_arn=None, seed=2026):
    """Solve a wedding or revise a snapshot after applying guest/table changes.

    Rebalance receives the complete updated event and the previous guest-to-table
    mapping. Hard constraints are feasibility gates throughout optimization.
    """
    start = perf_counter()
    if mode not in ("initial", "rebalance"):
        raise ValueError("mode must be initial or rebalance")
    rebalance = mode == "rebalance"
    if rebalance and previous_assignments is None:
        raise ValueError("Rebalance requires previous_assignments")
    tables, guests, constraints = validate_event(tables, guests, constraints)
    if sum(table.capacity for table in tables) < len(guests):
        raise SeatingError("The hall has fewer seats than guests")
    plan = _Plan(tables, guests, constraints, dict(previous_assignments) if rebalance else {})
    touched = set()
    if guests:
        if rebalance:
            touched = plan.seed_rebalance()
        else:
            plan.seed_initial()
        plan.anneal(2400 if rebalance else 4500, seed, touched)
    version = snapshot_version if snapshot_version is not None else (2 if rebalance else 1)
    return _result(plan, rebalance, version, execution_arn, start)
