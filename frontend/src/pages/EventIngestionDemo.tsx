import { useMemo, useState } from "react";
import { postJson } from "../api/client";
import { JsonBlock } from "../components/JsonBlock";
import { SectionCard } from "../components/SectionCard";

const samples = {
  valid: {
    producer: "order-service",
    event_type: "order_created",
    event_version: "1.0",
    payload: {
      event_type: "order_created",
      event_version: "1.0",
      order_id: "ord_123",
      user_id: "user_456",
      amount: 149.99,
      currency: "USD",
      created_at: "2026-07-03T12:00:00Z",
      items: [{ sku: "sku_1", quantity: 2 }],
    },
  },
  invalid: {
    producer: "order-service",
    event_type: "order_created",
    event_version: "1.0",
    payload: {
      event_type: "order_created",
      event_version: "1.0",
      order_id: "ord_123",
      user_id: "user_456",
      amount: "149.99 dollars",
      currency: "USD",
      created_at: "2026-07-03T12:00:00Z",
      items: [{ sku: "sku_1", quantity: 2 }],
    },
  },
};

export default function EventIngestionDemo() {
  const [body, setBody] = useState(JSON.stringify(samples.valid, null, 2));
  const [result, setResult] = useState<any | null>(null);
  const summary = useMemo(() => {
    try {
      const parsed = JSON.parse(body);
      return `${parsed.event_type} v${parsed.event_version} from ${parsed.producer}`;
    } catch {
      return "Invalid JSON";
    }
  }, [body]);

  const send = async () => {
    const parsed = JSON.parse(body);
    setResult(await postJson<any>("/api/events", parsed));
  };

  const sendBatch = async () => {
    setResult(await postJson<any>("/api/events/batch", { events: [samples.valid, samples.invalid] }));
  };

  return (
    <div className="grid gap-6 xl:grid-cols-[1.2fr_1fr]">
      <SectionCard title="Event Ingestion Demo" subtitle={`Selected sample: ${summary}`} action={<div className="flex gap-2"><button className="rounded-xl border border-slate-700 px-4 py-2 text-sm text-slate-200" onClick={() => setBody(JSON.stringify(samples.valid, null, 2))}>Load valid sample</button><button className="rounded-xl border border-slate-700 px-4 py-2 text-sm text-slate-200" onClick={() => setBody(JSON.stringify(samples.invalid, null, 2))}>Load invalid sample</button></div>}>
        <textarea className="min-h-[34rem] w-full rounded-2xl border border-slate-800 bg-slate-950 p-4 font-mono text-xs text-slate-200" value={body} onChange={(event) => setBody(event.target.value)} />
        <div className="mt-4 flex gap-3">
          <button className="rounded-xl bg-brand-600 px-4 py-2 text-sm font-medium text-white" onClick={send}>Send event</button>
          <button className="rounded-xl border border-slate-700 px-4 py-2 text-sm text-slate-200" onClick={sendBatch}>Send valid + invalid batch</button>
        </div>
      </SectionCard>
      <SectionCard title="Immediate Validation Result" subtitle="The platform explains what happened, why it matters, and where the event went.">
        {result ? <JsonBlock value={result} /> : <p className="text-sm text-slate-400">Send a sample event to see routing, validation errors, and quarantine behavior.</p>}
      </SectionCard>
    </div>
  );
}
