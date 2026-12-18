import { Result } from "../types/seating";
export function ChurnDiffDrawer({ result }: { result: Result }) {
  const diff = result.rebalance_diff;
  return (
    <>
      <p>
        v{result.snapshot_version - 1} → v{result.snapshot_version} ·{" "}
        {result.metrics.stability_pct}% seating stability
      </p>
      {(
        [
          ["New guests", diff.added_guests, "green"],
          ["Relocated guests", diff.moved_guests, "gold"],
        ] as const
      ).map(([title, entries, color]) => (
        <section key={title}>
          <h3 className={color}>
            {title} · {entries.length}
          </h3>
          {entries.map((g) => (
            <article key={g.guest_id}>
              <b>{g.name}</b>
              <span className={color}>
                {" "}
                {g.from_table ?? "New"} → {g.to_table}
              </span>
              <p>{g.reason}</p>
            </article>
          ))}
        </section>
      ))}
    </>
  );
}
