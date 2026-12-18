"""Seating schemas and validation for JSON-compatible Python data."""

from dataclasses import asdict, dataclass, fields


HEATER_WARM = "HEATER_WARM"
INDOOR_NEUTRAL = "INDOOR_NEUTRAL"
DOOR_DRAUGHT = "DOOR_DRAUGHT"
THERMAL_ZONES = (HEATER_WARM, INDOOR_NEUTRAL, DOOR_DRAUGHT)
PREFERENCE_ZONES = (*THERMAL_ZONES, "near_stage", "near_dj", "prefers_quiet")
CONSTRAINT_TYPES = (
    "SEPARATE_GUESTS", "KEEP_TOGETHER", "REQUIRE_WHEELCHAIR",
    "REQUIRE_WARM_ZONE", "PREFER_ZONE",
)


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _nonempty(value):
    return isinstance(value, str) and bool(value.strip())


class _Schema:
    @classmethod
    def from_dict(cls, payload):
        _require(isinstance(payload, dict), f"{cls.__name__} must be an object")
        unknown = payload.keys() - {field.name for field in fields(cls)}
        _require(not unknown, f"Unknown {cls.__name__} fields: {sorted(unknown)}")
        try:
            return cls(**payload)
        except TypeError as error:
            raise ValueError(f"Invalid {cls.__name__}: {error}") from error

    def to_dict(self):
        return asdict(self)


@dataclass(frozen=True)
class Table(_Schema):
    table_id: str
    label: str
    row: int
    col: int
    capacity: int
    thermal_zone: str
    wheelchair_slots: int
    near_stage: bool
    near_dj: bool
    near_exit_draught: bool

    def __post_init__(self):
        _require(_nonempty(self.table_id) and _nonempty(self.label), "Table needs an ID and label")
        _require(all(type(value) is int for value in (
            self.row, self.col, self.capacity, self.wheelchair_slots,
        )), "Table coordinates and seat counts must be integers")
        _require(min(self.row, self.col) >= 0, "Table coordinates must be nonnegative")
        _require(self.capacity > 0 and 0 <= self.wheelchair_slots <= self.capacity,
                 "Invalid capacity or wheelchair slots")
        _require(self.thermal_zone in THERMAL_ZONES, "Unknown thermal zone")
        _require(all(type(flag) is bool for flag in (
            self.near_stage, self.near_dj, self.near_exit_draught,
        )), "Table proximity flags must be booleans")


@dataclass(frozen=True)
class Guest(_Schema):
    guest_id: str
    name: str
    family_group: str
    side: str
    age_group: str
    vip_tier: int
    needs_wheelchair: bool
    cold_sensitive: bool
    prefers_quiet: bool
    prefers_dj: bool
    is_late_rsvp: bool

    def __post_init__(self):
        _require(all(map(_nonempty, (self.guest_id, self.name, self.family_group))),
                 "Guest needs an ID, name, and family group")
        _require(self.side in ("BRIDE", "GROOM"), "Guest side must be BRIDE or GROOM")
        _require(self.age_group in ("ELDERLY", "ADULT", "YOUNG_ADULT", "CHILD"), "Unknown age group")
        _require(type(self.vip_tier) is int and 1 <= self.vip_tier <= 3, "VIP tier must be 1 through 3")
        _require(all(type(flag) is bool for flag in (
            self.needs_wheelchair, self.cold_sensitive, self.prefers_quiet,
            self.prefers_dj, self.is_late_rsvp,
        )), "Guest preference and access flags must be booleans")

    @property
    def needs_warmth(self):
        return self.age_group == "ELDERLY" or self.cold_sensitive


@dataclass(frozen=True)
class Constraint(_Schema):
    constraint_id: str
    type: str
    severity: str
    guest_ids: tuple[str, ...]
    reason: str
    min_table_distance: int | None = None
    zone: str | None = None

    def __post_init__(self):
        _require(_nonempty(self.constraint_id) and _nonempty(self.reason),
                 "Constraint needs an ID and reason")
        _require(self.type in CONSTRAINT_TYPES, "Unknown constraint type")
        _require(self.severity in ("HARD", "SOFT"), "Unknown constraint severity")
        _require(isinstance(self.guest_ids, (list, tuple)) and self.guest_ids and
                 all(map(_nonempty, self.guest_ids)), "Constraint needs a list of guest IDs")
        object.__setattr__(self, "guest_ids", tuple(self.guest_ids))
        _require(len(set(self.guest_ids)) == len(self.guest_ids), "Constraint guest IDs must be unique")
        if self.type in ("SEPARATE_GUESTS", "KEEP_TOGETHER"):
            _require(len(self.guest_ids) >= 2, f"{self.type} needs at least two guests")
        if self.type == "SEPARATE_GUESTS":
            _require(type(self.min_table_distance) is int and self.min_table_distance >= 1,
                     "SEPARATE_GUESTS needs a positive min_table_distance")
        else:
            _require(self.min_table_distance is None, "min_table_distance is only for SEPARATE_GUESTS")
        if self.type == "PREFER_ZONE":
            _require(self.severity == "SOFT" and self.zone in PREFERENCE_ZONES,
                     "PREFER_ZONE needs SOFT severity and a supported zone")
        else:
            _require(self.zone is None, "zone is only for PREFER_ZONE")
        if self.type in ("SEPARATE_GUESTS", "REQUIRE_WHEELCHAIR"):
            _require(self.severity == "HARD", f"{self.type} requires HARD severity")

    def to_dict(self):
        return {key: value for key, value in {**asdict(self), "guest_ids": list(self.guest_ids)}.items()
                if value is not None}


def validate_event(tables, guests, constraints=()):
    """Normalize dataclasses or decoded JSON and validate cross-references."""
    normalized = []
    for items, schema, id_field in (
        (tables, Table, "table_id"), (guests, Guest, "guest_id"),
        (constraints, Constraint, "constraint_id"),
    ):
        records = tuple(item if isinstance(item, schema) else schema.from_dict(item) for item in items)
        _require(len({getattr(item, id_field) for item in records}) == len(records),
                 f"Duplicate {schema.__name__} IDs")
        normalized.append(records)
    tables, guests, constraints = normalized
    guest_ids = {guest.guest_id for guest in guests}
    for constraint in constraints:
        _require(guest_ids.issuperset(constraint.guest_ids),
                 f"Unknown guest in constraint {constraint.constraint_id}")
    return tables, guests, constraints


@dataclass(frozen=True)
class Metrics(_Schema):
    total_guests: int
    hard_violations: int
    warm_zone_satisfaction_pct: float
    family_cohesion_pct: float
    overall_comfort_score: float
    guests_moved_count: int
    stability_pct: float

    def __post_init__(self):
        counts = (self.total_guests, self.hard_violations, self.guests_moved_count)
        percentages = (self.warm_zone_satisfaction_pct, self.family_cohesion_pct,
                       self.overall_comfort_score, self.stability_pct)
        _require(all(type(count) is int and count >= 0 for count in counts), "Invalid metric count")
        _require(self.guests_moved_count <= self.total_guests, "Moved count exceeds guest count")
        _require(all(type(value) in (int, float) and 0 <= value <= 100 for value in percentages),
                 "Percentage and comfort metrics must be between 0 and 100")


@dataclass(frozen=True)
class TableSummary(_Schema):
    table_id: str
    capacity: int
    thermal_zone: str
    guest_ids: list[str]
    wheelchair_slots: int
    wheelchair_slots_used: int

    def __post_init__(self):
        _require(_nonempty(self.table_id) and self.thermal_zone in THERMAL_ZONES,
                 "Invalid table summary ID or zone")
        _require(isinstance(self.guest_ids, list) and all(map(_nonempty, self.guest_ids)),
                 "Table summary guest_ids must be a list of IDs")
        _require(all(type(value) is int for value in (
            self.capacity, self.wheelchair_slots, self.wheelchair_slots_used,
        )) and self.capacity > 0 and 0 <= self.wheelchair_slots_used <= self.wheelchair_slots <= self.capacity,
                 "Invalid table summary seat counts")


@dataclass(frozen=True)
class AddedGuest(_Schema):
    guest_id: str
    name: str
    to_table: str
    reason: str

    def __post_init__(self):
        _require(all(map(_nonempty, (self.guest_id, self.name, self.to_table, self.reason))),
                 "Added guest entry needs an ID, name, destination, and reason")


@dataclass(frozen=True)
class MovedGuest(_Schema):
    guest_id: str
    name: str
    from_table: str
    to_table: str
    reason: str

    def __post_init__(self):
        _require(all(map(_nonempty, (self.guest_id, self.name, self.from_table, self.to_table, self.reason))),
                 "Moved guest entry needs an ID, name, source, destination, and reason")
        _require(self.from_table != self.to_table, "Moved guest must change tables")


@dataclass(frozen=True)
class RebalanceDiff(_Schema):
    added_guests: list[AddedGuest]
    moved_guests: list[MovedGuest]

    @classmethod
    def from_dict(cls, payload):
        _require(isinstance(payload, dict), "RebalanceDiff must be an object")
        data = dict(payload)
        for key, schema in (("added_guests", AddedGuest), ("moved_guests", MovedGuest)):
            _require(isinstance(data.get(key), list), f"{key} must be a list")
            data[key] = [schema.from_dict(guest) for guest in data[key]]
        return super().from_dict(data)


@dataclass(frozen=True)
class SolverResult(_Schema):
    snapshot_version: int
    execution_arn: str | None
    solve_time_ms: int
    metrics: Metrics
    assignments: dict[str, str]
    table_summaries: list[TableSummary]
    rebalance_diff: RebalanceDiff

    def __post_init__(self):
        _require(type(self.snapshot_version) is int and self.snapshot_version >= 1,
                 "snapshot_version must be a positive integer")
        _require(self.execution_arn is None or _nonempty(self.execution_arn),
                 "execution_arn must be a string or null")
        _require(type(self.solve_time_ms) is int and self.solve_time_ms >= 0,
                 "solve_time_ms must be a nonnegative integer")
        _require(isinstance(self.assignments, dict) and all(
            _nonempty(guest) and _nonempty(table) for guest, table in self.assignments.items()
        ), "assignments must map guest IDs to table IDs")
        _require(len(self.assignments) == self.metrics.total_guests, "Guest count disagrees with assignments")
        _require(len(self.rebalance_diff.moved_guests) == self.metrics.guests_moved_count,
                 "Moved count disagrees with rebalance diff")

    @classmethod
    def from_dict(cls, payload):
        _require(isinstance(payload, dict), "SolverResult must be an object")
        data = dict(payload)
        try:
            data["metrics"] = Metrics.from_dict(data["metrics"])
            _require(isinstance(data["table_summaries"], list), "table_summaries must be a list")
            data["table_summaries"] = [TableSummary.from_dict(table) for table in data["table_summaries"]]
            data["rebalance_diff"] = RebalanceDiff.from_dict(data["rebalance_diff"])
        except (KeyError, TypeError) as error:
            raise ValueError(f"Invalid SolverResult: {error}") from error
        return super().from_dict(data)
