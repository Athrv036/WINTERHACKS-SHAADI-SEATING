import { Zap, UserPlus, FlameKindling, Crown } from "lucide-react";
const scenarios = [
  ["late_rsvp_bua", "+8 Late Guests: Bua's Family", UserPlus],
  ["heater_failure", "Heater Failure: T03 & T04", FlameKindling],
  ["boss_vips", "+6 Surprise VIPs: Groom's Boss", Crown],
] as const;
export function ChaosControlBar({
  busy,
  used,
  solved,
  run,
}: {
  busy: boolean;
  used: string[];
  solved: boolean;
  run: (id: string) => void;
}) {
  return (
    <section className="card chaos">
      <h2>
        <Zap className="gold" />
        Wedding chaos
      </h2>
      {scenarios.map(([id, name, Icon]) => (
        <button
          key={id}
          disabled={busy || !solved || used.includes(id)}
          onClick={() => run(id)}
        >
          <Icon />
          {name}
          <span>{used.includes(id) ? "✓" : "›"}</span>
        </button>
      ))}
    </section>
  );
}
