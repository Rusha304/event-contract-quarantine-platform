import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useParams } from "react-router-dom";
import { getJson, postJson } from "../api/client";
import { Badge } from "../components/Badge";
import { EmptyState } from "../components/EmptyState";
import { JsonBlock } from "../components/JsonBlock";
import { SectionCard } from "../components/SectionCard";

export default function QuarantineDetail() {
  const { quarantineId = "" } = useParams();
  const queryClient = useQueryClient();
  const query = useQuery({ queryKey: ["quarantine-detail", quarantineId], queryFn: () => getJson<any>(`/api/quarantine/${quarantineId}`) });
  const [editor, setEditor] = useState<string>("");
  const [result, setResult] = useState<any | null>(null);

  if (query.isLoading) return <div className="text-slate-300">Loading quarantined event...</div>;
  if (query.isError || !query.data) return <EmptyState title="Quarantined event not found" detail="Select a quarantined event from the inbox." />;

  const detail = query.data;
  const payloadText = editor || JSON.stringify(detail.corrected_payload_json ?? detail.raw_payload_json, null, 2);

  const revalidate = async () => {
    const parsed = JSON.parse(payloadText);
    const response = await postJson<any>(`/api/quarantine/${quarantineId}/revalidate`, { payload: parsed });
    setResult(response);
  };

  const replay = async () => {
    const parsed = JSON.parse(payloadText);
    const response = await postJson<any>(`/api/quarantine/${quarantineId}/replay`, { payload: parsed });
    setResult(response);
    await queryClient.invalidateQueries({ queryKey: ["quarantine-detail", quarantineId] });
  };

  return (
    <div className="space-y-6">
      <SectionCard title="Plain-English Explanation" subtitle="What happened, why it matters, and what to do next.">
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-2">
            <Badge label={detail.severity} tone={detail.severity === "critical" ? "danger" : "warning"} />
            <Badge label={detail.status} tone="info" />
            <p className="text-sm text-slate-400">{detail.producer} · {detail.event_type} v{detail.event_version}</p>
          </div>
          <p className="text-lg text-white">{detail.plain_english}</p>
          <p className="text-sm text-slate-300">This matters because downstream consumers may rely on this event for analytics, finance reporting, warehouse orchestration, or ML features. Correct the payload, revalidate it, and only replay once the backend confirms it is contract-safe.</p>
        </div>
      </SectionCard>

      <div className="grid gap-6 xl:grid-cols-[1.1fr_1fr]">
        <SectionCard title="Field-Level Validation Errors" subtitle="Deterministic JSON Schema evidence for this quarantine decision.">
          <div className="space-y-4">
            {detail.validation_errors_json.map((error: any) => (
              <div key={`${error.field_path}-${error.error_code}`} className="rounded-xl border border-slate-800 bg-slate-950/60 p-4 text-sm">
                <p className="font-medium text-white">{error.message}</p>
                <div className="mt-2 grid gap-2 md:grid-cols-2 text-slate-300">
                  <p><span className="text-slate-500">Field:</span> {error.field_path}</p>
                  <p><span className="text-slate-500">Expected:</span> {error.expected}</p>
                  <p><span className="text-slate-500">Received:</span> {error.received}</p>
                  <p><span className="text-slate-500">Suggestion:</span> {error.suggestion}</p>
                </div>
              </div>
            ))}
          </div>
        </SectionCard>
        <SectionCard title="Affected Consumers" subtitle="Teams that may experience data quality impact if the issue continues.">
          <div className="space-y-3">
            {detail.affected_consumers.length === 0 ? <p className="text-sm text-slate-400">No consumer metadata matched this event type.</p> : detail.affected_consumers.map((consumer: any) => (
              <div key={consumer.consumer} className="rounded-xl border border-slate-800 bg-slate-950/60 p-4">
                <div className="flex items-center justify-between gap-4">
                  <p className="font-medium text-white">{consumer.consumer}</p>
                  <Badge label={consumer.impact_level} tone={consumer.impact_level === "high" ? "danger" : "warning"} />
                </div>
                <p className="mt-2 text-sm text-slate-300">{consumer.why}</p>
                <p className="mt-2 text-sm text-slate-500">{consumer.suggested_communication}</p>
              </div>
            ))}
          </div>
        </SectionCard>
      </div>

      <div className="grid gap-6 xl:grid-cols-2">
        <SectionCard title="Raw Payload Viewer" subtitle="Original event body that failed contract validation.">
          <JsonBlock value={detail.raw_payload_json} />
        </SectionCard>
        <SectionCard title="Correct, Revalidate, and Replay" subtitle="Edit the payload, confirm it validates, then safely replay it.">
          <textarea className="min-h-[24rem] w-full rounded-2xl border border-slate-800 bg-slate-950 p-4 font-mono text-xs text-slate-200" value={payloadText} onChange={(event) => setEditor(event.target.value)} />
          <div className="mt-4 flex gap-3">
            <button className="rounded-xl border border-slate-700 px-4 py-2 text-sm text-slate-200" onClick={revalidate}>Revalidate</button>
            <button className="rounded-xl bg-brand-600 px-4 py-2 text-sm font-medium text-white" onClick={replay}>Replay after validation</button>
          </div>
          {result ? <div className="mt-4"><JsonBlock value={result} /></div> : null}
        </SectionCard>
      </div>
    </div>
  );
}
