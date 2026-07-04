import { useState } from "react";
import { postJson } from "../api/client";
import { Badge } from "../components/Badge";
import { EmptyState } from "../components/EmptyState";
import { SectionCard } from "../components/SectionCard";

const sampleSchema = {
  old_version: "1.0",
  known_consumer_fields: ["order_id", "amount", "currency"],
  new_schema: {
    type: "object",
    properties: {
      event_type: { type: "string", const: "order_created" },
      event_version: { type: "string", const: "2.0" },
      order_id: { type: "string", minLength: 12 },
      customer_id: { type: "string" },
      amount: { type: "string" },
      currency: { type: "string", enum: ["USD", "EUR"] },
      created_at: { type: "string", format: "date-time" }
    },
    required: ["event_type", "event_version", "order_id", "customer_id", "amount", "currency", "created_at"],
    additionalProperties: false,
  },
};

export default function SchemaCompatibility() {
  const [eventType, setEventType] = useState("order_created");
  const [payload, setPayload] = useState(JSON.stringify(sampleSchema, null, 2));
  const [result, setResult] = useState<any | null>(null);

  const runCheck = async () => {
    setResult(await postJson<any>(`/api/contracts/${eventType}/compatibility-check`, JSON.parse(payload)));
  };

  return (
    <div className="grid gap-6 xl:grid-cols-[1.1fr_1fr]">
      <SectionCard title="Schema Compatibility Analyzer" subtitle="Compare a proposed contract change against a previous registered version.">
        <div className="mb-4">
          <label className="text-sm text-slate-400">Event type</label>
          <input className="mt-2 w-full rounded-xl border border-slate-800 bg-slate-950 px-3 py-2 text-sm text-white" value={eventType} onChange={(event) => setEventType(event.target.value)} />
        </div>
        <textarea className="min-h-[30rem] w-full rounded-2xl border border-slate-800 bg-slate-950 p-4 font-mono text-xs text-slate-200" value={payload} onChange={(event) => setPayload(event.target.value)} />
        <button className="mt-4 rounded-xl bg-brand-600 px-4 py-2 text-sm font-medium text-white" onClick={runCheck}>Run compatibility check</button>
      </SectionCard>
      <SectionCard title="Compatibility Output" subtitle="Breaking, risky, safe, and informational changes with migration notes.">
        {!result ? (
          <EmptyState title="No compatibility result yet" detail="Run a comparison to surface downstream schema risk before activation." />
        ) : (
          <div className="space-y-4 text-sm">
            <Badge label={result.compatibility_status} tone={result.compatibility_status === "compatible" ? "success" : result.compatibility_status === "risky" ? "warning" : "danger"} />
            <div>
              <p className="font-medium text-white">Breaking changes</p>
              <ul className="mt-2 space-y-2 text-slate-300">{result.breaking_changes.map((item: string) => <li key={item}>{item}</li>)}</ul>
            </div>
            <div>
              <p className="font-medium text-white">Risky changes</p>
              <ul className="mt-2 space-y-2 text-slate-300">{result.risky_changes.map((item: string) => <li key={item}>{item}</li>)}</ul>
            </div>
            <div>
              <p className="font-medium text-white">Recommendations</p>
              <ul className="mt-2 space-y-2 text-slate-300">{result.recommendations.map((item: string) => <li key={item}>{item}</li>)}</ul>
            </div>
          </div>
        )}
      </SectionCard>
    </div>
  );
}
