import { Sparkles, ArrowUp, LockKeyhole, Heart, Plus } from "lucide-react";
import { useState } from "react";
import { Rule, Trace, label } from "../types/seating";
const presets = [
  ["Uncle feud", "Keep Ramesh Uncle and Suresh Uncle 4 tables apart"],
  ["Warm Dadi", "Dadi ko heater ke paas bithao"],
  ["VIP stage", "Seat Taiji near the stage"],
];
export function StrandsCopilotPanel({
  rules,
  trace,
  busy,
  parse,
}: {
  rules: Rule[];
  trace: Trace[];
  busy: boolean;
  parse: (text: string) => void;
}) {
  const [text, setText] = useState("");
  return (
    <section className="card copilot">
      <h2>
        <Sparkles className="gold" />
        Strands Copilot
      </h2>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (text.trim()) parse(text.trim());
        }}
      >
        <textarea
          aria-label="Seating request"
          placeholder="Keep Ramesh Uncle away from Suresh Uncle…"
          value={text}
          onChange={(e) => setText(e.target.value)}
          maxLength={2000}
        />
        <button aria-label="Add constraint" disabled={busy || !text.trim()}>
          <ArrowUp />
        </button>
      </form>
      <div className="pills">
        {presets.map(([name, prompt]) => (
          <button
            key={name}
            disabled={busy || rules.some((r) => r.reason === prompt)}
            title={prompt}
            onClick={() => {
              setText(prompt);
              parse(prompt);
            }}
          >
            <Plus />
            {name}
          </button>
        ))}
      </div>
      <h3>
        Active constraints <span>{rules.length}</span>
      </h3>
      <div className="scroll" key={rules.length}>
        {trace.length > 0 && (
          <details>
            <summary>Tool trace · {trace.at(-1)?.mode}</summary>
            <pre>{JSON.stringify(trace, null, 2)}</pre>
          </details>
        )}
        {rules.map((rule) => (
          <details key={rule.constraint_id}>
            <summary>
              {rule.severity === "HARD" ? (
                <LockKeyhole className="gold" />
              ) : (
                <Heart className="pink" />
              )}
              <span>{rule.reason}</span>
            </summary>
            <p>
              {label(rule.type)} · {rule.severity}{" "}
              {rule.min_table_distance &&
                " · " + rule.min_table_distance + " tables"}{" "}
              {rule.zone && label(rule.zone)}
              <br />
              {rule.guest_ids.join(", ")}
            </p>
          </details>
        ))}
      </div>
    </section>
  );
}
