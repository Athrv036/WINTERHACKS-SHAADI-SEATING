import { PanelProps } from "../types/seating";
export function AwsTracePanel({ result, trace }: PanelProps) {
  return (
    <>
      <p>Execution ARN / ID</p>
      <code>
        {result?.execution_arn ||
          result?.execution_id ||
          "Unavailable in local mode"}
      </code>
      <p>Solve time · {result ? result.solve_time_ms + " ms" : "—"}</p>
      <p>
        Snapshots ·{" "}
        {Array.from(
          { length: (result?.snapshot_version ?? 0) + 1 },
          (_, i) => "v" + i,
        ).join(" → ")}
      </p>
      <h3>Strands tool calls</h3>
      <pre>{JSON.stringify(trace, null, 2)}</pre>
    </>
  );
}
