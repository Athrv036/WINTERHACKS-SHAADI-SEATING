export interface Table {
  table_id: string;
  row: number;
  col: number;
  thermal_zone: string;
  wheelchair_slots: number;
  capacity: number;
}
export interface Guest {
  guest_id: string;
  name: string;
  age_group: string;
  vip_tier: number;
  needs_wheelchair: boolean;
  cold_sensitive: boolean;
}
export interface Rule {
  constraint_id: string;
  type: string;
  severity: string;
  guest_ids: string[];
  reason: string;
  zone?: string;
  min_table_distance?: number;
}
export interface Wedding {
  tables: Table[];
  guests: Guest[];
  constraints: Rule[];
}
export interface Change {
  guest_id: string;
  name: string;
  from_table?: string;
  to_table: string;
  reason: string;
}
export interface Result {
  snapshot_version: number;
  execution_arn: string | null;
  execution_id?: string;
  solve_time_ms: number;
  assignments: Record<string, string>;
  metrics: {
    total_guests: number;
    hard_violations: number;
    overall_comfort_score: number;
    warm_zone_satisfaction_pct: number;
    family_cohesion_pct: number;
    stability_pct: number;
  };
  table_summaries: Pick<Table, "table_id" | "thermal_zone">[];
  rebalance_diff: { added_guests: Change[]; moved_guests: Change[] };
}
export interface Trace {
  tool: string;
  mode: string;
  inputs: unknown;
  outputs: unknown;
}
export type PanelProps = { result?: Result; trace: Trace[] };
export const label = (value: string) =>
  value.toLowerCase().replaceAll("_", " ");
export function applyPreset(
  event: Wedding,
  result: Result,
  scenario: string,
): Wedding {
  const added = result.rebalance_diff.added_guests;
  const bua = scenario === "late_rsvp_bua";
  const guests = added.map(({ guest_id, name }) => {
    const elder = ["G401", "G402", "G409", "G410"].includes(guest_id);
    return {
      guest_id,
      name,
      age_group: elder ? "ELDERLY" : "ADULT",
      vip_tier: bua ? 2 : 1,
      needs_wheelchair: bua && elder,
      cold_sensitive: elder,
    };
  });
  const ids = guests.map((g) => g.guest_id);
  const rules = bua
    ? [
        {
          constraint_id: "C06",
          type: "SEPARATE_GUESTS",
          severity: "HARD",
          guest_ids: ["G401", "G029"],
          min_table_distance: 3,
          reason: "Keep Shanti Bua and Suresh Uncle apart",
        },
      ]
    : scenario === "boss_vips"
      ? [
          {
            constraint_id: "C07",
            type: "PREFER_ZONE",
            severity: "SOFT",
            guest_ids: ids,
            zone: "near_stage",
            reason: "Seat the boss’s family near the stage",
          },
          {
            constraint_id: "C08",
            type: "REQUIRE_WARM_ZONE",
            severity: "HARD",
            guest_ids: ids,
            reason: "Keep the visiting VIP family warm",
          },
        ]
      : [];
  return {
    ...event,
    guests: [...event.guests, ...guests],
    constraints: [...event.constraints, ...rules],
  };
}
