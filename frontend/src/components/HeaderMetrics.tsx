import { ShieldCheck, Heart, Flame, Users, Activity } from "lucide-react";
import { Result } from "../types/seating";
export function HeaderMetrics({ result }: { result?: Result }) {
  const m = result?.metrics;
  return (
    <section className="metrics card">
      {(
        [
          [ShieldCheck, "Hard violations", m?.hard_violations, "#5ee2b4"],
          [Heart, "Overall comfort", m?.overall_comfort_score, "#fb91b1"],
          [Flame, "Warm zone", m?.warm_zone_satisfaction_pct, "#ffb956"],
          [Users, "Family cohesion", m?.family_cohesion_pct, "#bdabff"],
          [
            Activity,
            "Seating stability",
            result?.snapshot_version! > 1 ? m?.stability_pct : undefined,
            "#7dd3fc",
          ],
        ] as const
      ).map(([Icon, title, value, color], i) => (
        <div key={title}>
          <span style={{ color, background: color + "15" }}>
            <Icon size={20} />
          </span>
          <div>
            {title}
            <strong>{value == null ? "—" : value + (i ? "%" : "")}</strong>
          </div>
        </div>
      ))}
    </section>
  );
}
