import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { useParams } from "react-router-dom";
import { postJson, getJson } from "../api/client";
import { Badge } from "../components/Badge";
import { EmptyState } from "../components/EmptyState";
import { JsonBlock } from "../components/JsonBlock";
import { SectionCard } from "../components/SectionCard";

export default function ContractDetail() {
  const { eventType = "" } = useParams();
  const query = useQuery({ queryKey: ["contract", eventType], queryFn: () => getJson<any>(`/api/contracts/${eventType}`) });
  const [compatibility, setCompatibility] = useState<any | null>(null);

  const latestVersion = useMemo(() => query.data?.versions?.[0], [query.data]);

  if (query.isLoading) return <div className="text-slate-300">Loading contract detail...</div>;
  if (query.isError || !query.data) return <EmptyState title="Contract not found" detail="Choose a registered contract from the contracts page." />;

  const compareLatestToPrevious = async () => {
    if (!query.data.versions[1] || !latestVersion) return;
    const result = await postJson<any>(`/api/contracts/${eventType}/compatibility-check`, {
      old_version: query.data.versions[1].version,
      new_schema: latestVersion.schema_json,
      known_consumer_fields: [],
    });
    setCompatibility(result);
  };

  return (
    <div className="space-y-6">
      <SectionCard title={query.data.event_type} subtitle={query.data.description}>
        <div className="grid gap-4 md:grid-cols-4 text-sm">
          <div><p className="text-slate-400">Owner team</p><p className="mt-1 text-white">{query.data.owner_team}</p></div>
          <div><p className="text-slate-400">Compatibility mode</p><p className="mt-1 text-white">{query.data.compatibility_mode}</p></div>
          <div><p className="text-slate-400">Created</p><p className="mt-1 text-white">{query.data.created_at}</p></div>
          <div><p className="text-slate-400">Updated</p><p className="mt-1 text-white">{query.data.updated_at}</p></div>
        </div>
      </SectionCard>

      <div className="grid gap-6 xl:grid-cols-[1.4fr_1fr]">
        <SectionCard title="JSON Schema Viewer" subtitle="The active schema contract used for deterministic validation.">
          <JsonBlock value={latestVersion?.schema_json} />
        </SectionCard>
        <SectionCard title="Version History" subtitle="Promotion state and stored examples.">
          <div className="space-y-4">
            {query.data.versions.map((version: any) => (
              <div key={version.id} className="rounded-xl border border-slate-800 bg-slate-950/60 p-4">
                <div className="flex items-center justify-between gap-4">
                  <div>
                    <p className="font-medium text-white">Version {version.version}</p>
                    <p className="text-sm text-slate-400">Created {version.created_at}</p>
                  </div>
                  <Badge label={version.status} tone={version.status === "active" ? "success" : "warning"} />
                </div>
              </div>
            ))}
            {query.data.versions.length > 1 ? (
              <button className="rounded-xl border border-brand-500/40 px-4 py-2 text-sm text-brand-300" onClick={compareLatestToPrevious}>Compare latest to previous version</button>
            ) : null}
          </div>
        </SectionCard>
      </div>

      <div className="grid gap-6 xl:grid-cols-2">
        <SectionCard title="Example Valid Payload" subtitle="Known-good sample for producer testing.">
          <JsonBlock value={latestVersion?.example_valid_payload_json} />
        </SectionCard>
        <SectionCard title="Example Invalid Payload" subtitle="Known-bad sample that should quarantine.">
          <JsonBlock value={latestVersion?.example_invalid_payload_json} />
        </SectionCard>
      </div>

      <SectionCard title="Compatibility Results" subtitle="Breaking, risky, and safe changes between versions.">
        {compatibility ? (
          <div className="grid gap-4 xl:grid-cols-4 text-sm">
            <div><p className="mb-2 font-medium text-white">Status</p><Badge label={compatibility.compatibility_status} tone={compatibility.compatibility_status === "compatible" ? "success" : compatibility.compatibility_status === "risky" ? "warning" : "danger"} /></div>
            <div><p className="mb-2 font-medium text-white">Breaking</p><ul className="space-y-2 text-slate-300">{compatibility.breaking_changes.map((item: string) => <li key={item}>{item}</li>)}</ul></div>
            <div><p className="mb-2 font-medium text-white">Risky</p><ul className="space-y-2 text-slate-300">{compatibility.risky_changes.map((item: string) => <li key={item}>{item}</li>)}</ul></div>
            <div><p className="mb-2 font-medium text-white">Safe</p><ul className="space-y-2 text-slate-300">{compatibility.safe_changes.map((item: string) => <li key={item}>{item}</li>)}</ul></div>
          </div>
        ) : (
          <EmptyState title="No comparison run yet" detail="Run the version comparison to see migration risk before promoting a new schema version." />
        )}
      </SectionCard>
    </div>
  );
}
