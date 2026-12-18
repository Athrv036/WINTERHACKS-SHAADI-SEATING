import { useEffect, useState, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Cloud,
  RotateCcw,
  X,
  WandSparkles,
  ArrowRightLeft,
} from "lucide-react";
import "@fontsource-variable/inter";
import "./style.css";
import { post } from "./api/client";
import { applyPreset, Wedding, Rule, Trace, Result } from "./types/seating";
import { HeaderMetrics } from "./components/HeaderMetrics";
import { BanquetFloorplan } from "./components/BanquetFloorplan";
import { StrandsCopilotPanel } from "./components/StrandsCopilotPanel";
import { ChaosControlBar } from "./components/ChaosControlBar";
import { ChurnDiffDrawer } from "./components/ChurnDiffDrawer";
import { AwsTracePanel } from "./components/AwsTracePanel";
import { TableInspectorModal } from "./components/TableInspectorModal";

function App() {
  const [event, setEvent] = useState<Wedding>();
  const [result, setResult] = useState<Result>();
  const [trace, setTrace] = useState<Trace[]>([]);
  const [pending, setPending] = useState<Rule[]>([]);
  const [used, setUsed] = useState<string[]>([]);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [panel, setPanel] = useState("");
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    if (panel) dialog.current?.showModal();
    else dialog.current?.close();
  }, [panel]);
  async function request(message: string, work: () => Promise<void>) {
    setBusy(message);
    setError("");
    try {
      await work();
    } catch (err) {
      setError(String(err instanceof Error ? err.message : err));
    } finally {
      setBusy("");
    }
  }
  function reset() {
    request("Preparing hall…", async () => {
      setEvent(await post<Wedding>("event/init"));
      setResult(undefined);
      setPending([]);
      setTrace([]);
      setUsed([]);
      setPanel("");
    });
  }
  useEffect(reset, []);
  function parse(text: string) {
    request("Parsing…", async () => {
      const data = await post<{ constraints: Rule[]; agent_trace: Trace[] }>(
        "constraints/parse",
        { text },
      );
      setTrace([...trace, ...data.agent_trace]);
      const active = [...pending, ...event!.constraints];
      const fresh = data.constraints.filter(
        (r) => !active.some((a) => a.constraint_id === r.constraint_id),
      );
      if (!fresh.length) throw Error("This constraint is already active.");
      setPending([...fresh, ...pending]);
    });
  }
  function solve(scenario?: string) {
    request(result ? "Rebalancing…" : "Generating…", async () => {
      const next = await post<Result>(
        result ? "seating/rebalance" : "seating/solve",
        result
          ? { scenario: scenario ?? "custom", new_constraints: pending }
          : { constraints: pending },
      );
      const updated = {
        ...event!,
        constraints: [...pending, ...event!.constraints],
      };
      setEvent(scenario ? applyPreset(updated, next, scenario) : updated);
      setPending([]);
      setResult(next);
      if (scenario) setUsed([...used, scenario]);
      if (result) setPanel("Seat churn report");
    });
  }
  const tables =
    event?.tables.map((t) => ({
      ...t,
      ...result?.table_summaries.find((s) => s.table_id === t.table_id),
    })) ?? [];
  const selected = tables.find((t) => t.table_id === panel);
  const report = "Seat churn report";
  const aws = "AWS execution trace";
  return (
    <main>
      <header>
        <div className="brand">
          <svg viewBox="0 0 52 52" aria-hidden="true">
            {Array.from({ length: 12 }, (_, i) => (
              <path
                key={i}
                transform={"rotate(" + i * 30 + " 26 26)"}
                d="M26 2 Q15 15 26 22 Q37 15 26 2Z"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.5"
              />
            ))}
            <circle cx="26" cy="26" r="4" fill="currentColor" />
          </svg>
          ShaadiSeat <b>AI</b>
        </div>
        <span className="subtitle">Winter Wedding Command Center</span>
        <button className="ml-auto" onClick={() => setPanel(aws)}>
          <Cloud /> AWS Trace
        </button>
        <button disabled={!!busy} onClick={reset}>
          <RotateCcw />
          Reset Wedding
        </button>
      </header>
      <HeaderMetrics result={result} />
      {error && (
        <div role="alert">
          {error}
          <button onClick={() => setError("")}>
            <X />
          </button>
        </div>
      )}
      {event ? (
        <div className="workspace">
          <BanquetFloorplan
            tables={tables}
            result={result}
            inspect={setPanel}
          />
          <aside>
            <StrandsCopilotPanel
              key={trace.length ? "active" : "empty"}
              busy={!!busy}
              trace={trace}
              rules={[...pending, ...event.constraints]}
              parse={parse}
            />
            <button
              className="primary"
              disabled={
                !!busy ||
                (!!result && !pending.length && result.snapshot_version === 1)
              }
              onClick={() =>
                result && !pending.length ? setPanel(report) : solve()
              }
            >
              {result && !pending.length ? (
                <ArrowRightLeft />
              ) : (
                <WandSparkles />
              )}
              {busy ||
                (!result
                  ? "Generate Optimal Seating"
                  : pending.length
                    ? "Apply constraints (" + pending.length + ")"
                    : result.snapshot_version > 1
                      ? "Seat churn report"
                      : "Seating generated")}
            </button>
            <ChaosControlBar
              busy={!!busy}
              solved={!!result}
              used={used}
              run={solve}
            />
          </aside>
        </div>
      ) : (
        <p>{busy || "Use Reset Wedding to retry."}</p>
      )}
      <dialog
        ref={dialog}
        className={selected ? "" : "drawer"}
        onCancel={() => setPanel("")}
        onClick={(e) => {
          if (e.target === dialog.current) setPanel("");
        }}
      >
        <div>
          <h2>
            {selected ? "Table " + panel : panel}
            <button
              aria-label="Close"
              className="ml-auto"
              onClick={() => setPanel("")}
            >
              <X />
            </button>
          </h2>
          {event && selected && (
            <TableInspectorModal
              event={{
                ...event,
                constraints: [...pending, ...event.constraints],
              }}
              result={result}
              table={selected}
            />
          )}
          {panel === aws && <AwsTracePanel result={result} trace={trace} />}
          {panel === report && result && <ChurnDiffDrawer result={result} />}
        </div>
      </dialog>
    </main>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
