import {
  Accessibility,
  Flame,
  Music2,
  Wind,
  Users,
  ArrowUp,
  Flower2,
} from "lucide-react";
import { Table, Result } from "../types/seating";
export function BanquetFloorplan({
  tables,
  result,
  inspect,
}: {
  tables: Table[];
  result?: Result;
  inspect: (id: string) => void;
}) {
  const diff = result?.rebalance_diff;
  const occupied = Object.values(result?.assignments ?? {});
  return (
    <section className="hall card">
      <div className="flex items-center justify-between">
        <h2>Banquet floorplan</h2>
        <small className="flex items-center gap-2">
          <Users size={15} />
          {occupied.length} / {tables.reduce((n, t) => n + t.capacity, 0)}{" "}
          seated · {tables.length} tables
        </small>
      </div>
      <div className="map">
        <div className="stage">
          <Flower2 /> Wedding stage <Flower2 />
        </div>
        <div className="dj">
          <Music2 /> DJ corner
        </div>
        <div className="heater">
          <Flame /> Heater banks
        </div>
        <div className="grid grid-cols-7 grid-rows-6 place-items-center min-h-0">
          {tables.map((t) => {
            const id = t.table_id;
            const added = diff?.added_guests.some((g) => g.to_table === id);
            const moved = diff?.moved_guests.some(
              (g) => g.from_table === id || g.to_table === id,
            );
            const count = occupied.filter((x) => x === id).length;
            return (
              <button
                key={id}
                style={{ gridRow: t.row + 1, gridColumn: t.col + 1 }}
                className={[
                  "tableBtn",
                  t.thermal_zone,
                  added ? "added" : "",
                  moved ? "moved" : "",
                ].join(" ")}
                onClick={() => inspect(id)}
                title={id + " · " + t.wheelchair_slots + " wheelchair spaces"}
              >
                {Array.from({ length: t.capacity }, (_, i) => (
                  <i
                    key={i}
                    style={{
                      transform:
                        "rotate(" +
                        (i * 360) / t.capacity +
                        "deg) translateY(-615%)",
                      opacity: i < count ? 1 : 0.46,
                    }}
                  />
                ))}
                <b>{id}</b>
                <span>
                  {count}/{t.capacity}
                </span>
                {t.wheelchair_slots > 0 && <Accessibility className="access" />}
              </button>
            );
          })}
        </div>
        <div className="entrance">
          <Wind /> Main entrance · Winter draught <ArrowUp />
        </div>
      </div>
      <footer>
        {[
          ["#ffc060", "Heater warm"],
          ["#94a6bf", "Indoor neutral"],
          ["#65c6ff", "Door draught"],
          ...(result && result.snapshot_version > 1
            ? [
                ["#49ebb2", "Added"],
                ["#ff922e", "Moved"],
              ]
            : []),
        ].map(([color, name]) => (
          <span key={name}>
            <i style={{ background: color }} />
            {name}
          </span>
        ))}
        <span>
          <Accessibility />
          Accessible
        </span>
      </footer>
    </section>
  );
}
