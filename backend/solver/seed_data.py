"""Deterministic wedding fixtures and independent chaos scenarios."""

from dataclasses import dataclass, replace
import random

from .models import Constraint, DOOR_DRAUGHT, Guest, HEATER_WARM, INDOOR_NEUTRAL, Table


SURNAMES = (
    "Sharma", "Kulkarni", "Malhotra", "Deshmukh", "Kapoor", "Joshi", "Verma", "Nair",
    "Bhatia", "Mehta", "Sethi", "Khanna", "Iyer", "Rao", "Chopra", "Patel", "Gupta",
    "Agarwal", "Singh", "Banerjee", "Ghosh", "Chawla", "Arora", "Saxena",
)
ELDERS = ("Kamla", "Leela", "Harish", "Om Prakash", "Vijay", "Sudha", "Usha", "Mohan", "Sharda")
ADULTS = ("Anjali", "Sanjay", "Kavita", "Manish", "Deepa", "Vikram", "Nisha", "Rajeev", "Preeti",
          "Kiran", "Neha", "Rakesh", "Pooja", "Ajay", "Pranav", "Rekha", "Sunil")
YOUTH = ("Aarav", "Ananya", "Kabir", "Meera", "Ishaan", "Riya", "Dev", "Diya", "Neel", "Tara")


@dataclass(frozen=True)
class Scenario:
    new_guests: tuple[Guest, ...] = ()
    new_constraints: tuple[Constraint, ...] = ()
    failed_heaters: tuple[str, ...] = ()

    def apply(self, tables, guests, constraints):
        updated = tuple(
            replace(table, thermal_zone=DOOR_DRAUGHT, label=f"{table.label} [heater failed]")
            if table.table_id in self.failed_heaters else table
            for table in tables
        )
        return updated, (*guests, *self.new_guests), (*constraints, *self.new_constraints)


def _tables():
    warm = [(row, col) for row in range(4) for col in range(3)]
    draught = [(5, col) for col in range(7)] + [(4, col) for col in range(3, 7)]
    neutral = [(row, col) for row in range(5) for col in range(7)
               if (row, col) not in warm and (row, col) not in draught][:-1]
    tables = []
    for zone, positions, label in (
        (HEATER_WARM, warm, "Heater"), (INDOOR_NEUTRAL, neutral, "Indoor"),
        (DOOR_DRAUGHT, draught, "Entrance"),
    ):
        for row, col in positions:
            number = len(tables) + 1
            tables.append(Table(
                f"T{number:02}", f"Table {number} ({label})", row, col, 10, zone,
                2 if zone == HEATER_WARM else int(col in (0, 3, 6)),
                row <= 2 and col <= 4, row <= 1 and col >= 5, zone == DOOR_DRAUGHT,
            ))
    return tuple(tables)


def generate_seed_data():
    """Return the tables, guests, and default constraints for a fresh event."""
    rng = random.Random(2026)
    guests = []
    named_guests = {
        "G001": "Kamla Devi (Dadi)", "G009": "Sharda Sharma (Taiji)",
        "G014": "Ramesh Uncle", "G029": "Suresh Uncle",
    }
    used_names = set(named_guests.values())

    def choose_name(first_names, surname):
        available = [f"{first} {surname}" for first in first_names
                     if f"{first} {surname}" not in used_names]
        name = rng.choice(available)
        used_names.add(name)
        return name

    family_sizes = [8] * 33 + [7] * 6 + [2] * 6
    for family, size in enumerate(family_sizes):
        surname = SURNAMES[family % len(SURNAMES)]
        elderly_count = 5 if family < 11 else 0
        wheelchair_count = 2 if family < 3 else int(family < 11)
        for member in range(size):
            guest_id = f"G{len(guests) + 1:03}"
            elderly = member < elderly_count
            if elderly:
                age, names = "ELDERLY", ELDERS
            elif member >= size - 2:
                age, names = ("CHILD" if member == size - 1 else "YOUNG_ADULT"), YOUTH
            else:
                age, names = "ADULT", ADULTS
            guests.append(Guest(
                guest_id, named_guests.get(guest_id) or choose_name(names, surname),
                f"FAM_{surname.upper()}_{family + 1:02}",
                "BRIDE" if family % 2 == 0 else "GROOM", age,
                1 if elderly or family in (0, 1) else 2, member < wheelchair_count,
                elderly, elderly, age == "YOUNG_ADULT" and family >= 11, False,
            ))

    college_ids = []
    for index in range(400 - len(guests)):
        guest_id = f"G{len(guests) + 1:03}"
        college_friend = index < 8
        if college_friend:
            college_ids.append(guest_id)
        guests.append(Guest(
            guest_id, choose_name(YOUTH if college_friend else ADULTS, SURNAMES[index % len(SURNAMES)]),
            f"FRIEND_{guest_id}", "BRIDE" if index % 2 == 0 else "GROOM",
            "YOUNG_ADULT" if college_friend else "ADULT", 3,
            False, False, False, college_friend, False,
        ))

    constraints = (
        Constraint("C01", "SEPARATE_GUESTS", "HARD", ("G014", "G029"),
                   "Ramesh Uncle and Suresh Uncle had a property dispute", min_table_distance=3),
        Constraint("C02", "REQUIRE_WARM_ZONE", "HARD", ("G009",),
                   "Bride's Taiji needs a seat away from the winter draught"),
        Constraint("C03", "KEEP_TOGETHER", "HARD", ("G006", "G008"),
                   "Dadi asked that her youngest grandchild sit with their parent"),
        Constraint("C04", "PREFER_ZONE", "SOFT", tuple(college_ids),
                   "The bride's college friends want to sit near the DJ", zone="near_dj"),
        Constraint("C05", "REQUIRE_WHEELCHAIR", "HARD", ("G001",),
                   "Dadi needs a wheelchair space at her table"),
    )
    return _tables(), tuple(guests), constraints


def _late_guests(names, family, id_start, elders, wheelchair_users, vip_tier):
    return tuple(
        Guest(f"G{id_start + index:03}", name, family, "GROOM", age, vip_tier,
              index < wheelchair_users, index < elders, index < elders, False, True)
        for index, (name, age) in enumerate(names)
    )


def get_chaos_scenarios():
    bua = _late_guests(
        (("Shanti Bua", "ELDERLY"), ("Inder Phupha", "ELDERLY"), ("Swati Sethi", "ADULT"),
         ("Rohit Sethi", "ADULT"), ("Tanya Sethi", "YOUNG_ADULT"), ("Aman Sethi", "YOUNG_ADULT"),
         ("Ira Sethi", "CHILD"), ("Aditi Sethi", "CHILD")),
        "FAM_BUA_SETHI", 401, 2, 2, 2,
    )
    boss = _late_guests(
        (("Rajiv Mehta", "ELDERLY"), ("Sushma Mehta", "ELDERLY"), ("Nandini Mehta", "ADULT"),
         ("Sameer Mehta", "ADULT"), ("Aditya Mehta", "YOUNG_ADULT"), ("Navya Mehta", "CHILD")),
        "FAM_BOSS_MEHTA", 409, 2, 0, 1,
    )
    boss_ids = tuple(guest.guest_id for guest in boss)
    return {
        "late_rsvp_bua": Scenario(bua, (
            Constraint("C06", "SEPARATE_GUESTS", "HARD", ("G401", "G029"),
                       "Shanti Bua and Suresh Uncle are still feuding", min_table_distance=3),
        )),
        "heater_failure": Scenario(failed_heaters=("T03", "T04")),
        "boss_vips": Scenario(boss, (
            Constraint("C07", "PREFER_ZONE", "SOFT", boss_ids,
                       "The groom's boss and family were promised seats near the stage", zone="near_stage"),
            Constraint("C08", "REQUIRE_WARM_ZONE", "HARD", boss_ids,
                       "Keep the visiting VIP family out of the draught and near a heater"),
        )),
    }
