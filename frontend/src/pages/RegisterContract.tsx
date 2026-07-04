import { useState } from "react";
import { postJson } from "../api/client";
import { JsonBlock } from "../components/JsonBlock";
import { SectionCard } from "../components/SectionCard";

const starterSchema = {
  event_type: "example_event",
  owner_team: "platform",
  description: "Example contract",
  compatibility_mode: "backward",
  version: "1.0",
  status: "draft",
  schema_json: {
    type: "object",
    properties: {
      event_type: { type: "string" },
      event_version: { type: "string" },
    },
    required: ["event_type", "event_version"],
    additionalProperties: false,
  },
  example_valid_payload_json: { event_type: "example_event", event_version: "1.0" },
  example_invalid_payload_json: { event_type: 42 },
  documentation: "Describe the event here.",
};

export default function RegisterContract() {
  const [payload, setPayload] = useState(JSON.stringify(starterSchema, null, 2));
  const [result, setResult] = useState<any | null>(null);
  const [error, setError] = useState<string | null>(null);

  const submit = async () => {
    try {
      const parsed = JSON.parse(payload);
      const response = await postJson<any>("/api/contracts", parsed);
      setResult(response);
      setError(null);
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div className="grid gap-6 xl:grid-cols-[1.25fr_1fr]">
      <SectionCard title="Register Contract" subtitle="Paste or author a versioned JSON Schema contract and save it to the registry." action={<button className="rounded-xl bg-brand-600 px-4 py-2 text-sm font-medium text-white" onClick={submit}>Save contract</button>}>
        <textarea className="min-h-[36rem] w-full rounded-2xl border border-slate-800 bg-slate-950 p-4 font-mono text-xs text-slate-200" value={payload} onChange={(event) => setPayload(event.target.value)} />
      </SectionCard>
      <div className="space-y-6">
        <SectionCard title="Validation Guidance" subtitle="Contracts should stay deterministic and backward-aware.">
          <ul className="space-y-2 text-sm text-slate-300">
            <li>Include example valid and invalid payloads so producers can self-test.</li>
            <li>Prefer additive optional fields when evolving schemas.</li>
            <li>Use `enum`, `format`, and range constraints to prevent downstream ambiguity.</li>
          </ul>
        </SectionCard>
        <SectionCard title="Submission Result" subtitle="The backend response after attempting to register the contract.">
          {error ? <p className="text-sm text-rose-300">{error}</p> : result ? <JsonBlock value={result} /> : <p className="text-sm text-slate-400">No request submitted yet.</p>}
        </SectionCard>
      </div>
    </div>
  );
}
