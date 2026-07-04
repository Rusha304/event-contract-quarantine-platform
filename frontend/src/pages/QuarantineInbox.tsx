import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { getJson } from "../api/client";
import { Badge } from "../components/Badge";
import { EmptyState } from "../components/EmptyState";
import { SectionCard } from "../components/SectionCard";

export default function QuarantineInbox() {
  const query = useQuery({ queryKey: ["quarantine"], queryFn: () => getJson<any[]>("/api/quarantine") });
  if (query.isLoading) return <div className="text-slate-300">Loading quarantine inbox...</div>;
  if (query.isError) return <EmptyState title="Quarantine unavailable" detail="The backend quarantine API could not be reached." />;
  const items = query.data ?? [];
  if (!items.length) return <EmptyState title="No quarantined events" detail="Bad events will appear here with plain-English failure explanations and replay actions." />;

  return (
    <SectionCard title="Quarantine Inbox" subtitle="Investigate malformed events grouped by producer, type, and failure pattern.">
      <div className="space-y-4">
        {items.map((item) => (
          <Link key={item.id} to={`/quarantine/${item.id}`} className="block rounded-2xl border border-slate-800 bg-slate-950/50 p-4 transition hover:border-brand-500/30 hover:bg-slate-900">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <p className="font-semibold text-white">{item.event_type}</p>
                  <Badge label={item.severity} tone={item.severity === "critical" ? "danger" : "warning"} />
                  <Badge label={item.status} tone="info" />
                </div>
                <p className="mt-2 text-sm text-slate-400">{item.producer} · first seen {item.first_seen_at} · last seen {item.last_seen_at}</p>
                <p className="mt-2 text-sm text-slate-300">{item.validation_errors?.[0]?.message}</p>
              </div>
              <div className="text-right text-sm text-slate-300">
                <p>Occurrences: {item.occurrence_count}</p>
                <p>SQS: {item.sqs_message_id ? "exported" : "pending"}</p>
                <p>Consumers affected: {item.affected_consumers.length}</p>
              </div>
            </div>
          </Link>
        ))}
      </div>
    </SectionCard>
  );
}
