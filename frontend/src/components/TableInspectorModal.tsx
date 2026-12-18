import { Wedding, Result, Table, label } from "../types/seating";
export function TableInspectorModal({
  event,
  result,
  table,
}: {
  event: Wedding;
  result?: Result;
  table: Table;
}) {
  const id = table.table_id;
  const diff = result?.rebalance_diff;
  const residents = event.guests.filter(
    (g) => result?.assignments[g.guest_id] === id,
  );
  const rules = event.constraints.filter((rule) =>
    residents.some((g) => rule.guest_ids.includes(g.guest_id)),
  );
  return (
    <>
      <p>
        {label(table.thermal_zone)} · {residents.length}/{table.capacity} seated
        · {table.wheelchair_slots} wheelchair spaces
      </p>
      {!residents.length && <p>No guests seated yet.</p>}
      {residents.map((g) => {
        const move = diff?.moved_guests.find((x) => x.guest_id === g.guest_id);
        return (
          <article key={g.guest_id}>
            {g.name}{" "}
            {diff?.added_guests.some((x) => x.guest_id === g.guest_id) && (
              <span className="green">New → {id}</span>
            )}
            {move && (
              <span className="gold">
                {move.from_table} → {id}
              </span>
            )}
            <div>
              {[
                g.age_group === "ELDERLY" && "Elderly",
                g.needs_wheelchair && "Wheelchair",
                g.vip_tier === 1 && "VIP",
                g.cold_sensitive && "Cold-sensitive",
              ].map((b) => b && <em key={b}>{b}</em>)}
            </div>
          </article>
        );
      })}
      {diff?.moved_guests
        .filter((g) => g.from_table === id)
        .map((g) => (
          <article className="gold" key={g.guest_id}>
            {g.name} · {id} → {g.to_table}
          </article>
        ))}
      <h3>Active constraints · {rules.length}</h3>
      {rules.map((r) => (
        <p key={r.constraint_id}>{r.reason}</p>
      ))}
    </>
  );
}
