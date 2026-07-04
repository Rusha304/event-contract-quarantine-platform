import { useQuery } from "@tanstack/react-query";
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip } from "recharts";
import { getJson } from "../api/client";
import { Badge } from "../components/Badge";
import { EmptyState } from "../components/EmptyState";
import { SectionCard } from "../components/SectionCard";

export default function ProducerQuality() {
  const query = useQuery({ queryKey: ["producers"], queryFn: () => getJson<any[]>("/api/producers") });
  if (query.isLoading) return <div className="text-slate-300">Loading producer quality...</div>;
  if (query.isError) return <EmptyState title="Producer analytics unavailable" detail="The producer quality API could not be reached." />;

  const producers = query.data ?? [];
  const best = [...producers].sort((a, b) => b.quality.quality_score - a.quality.quality_score).slice(0, 3);
  const worst = [...producers].sort((a, b) => a.quality.quality_score - b.quality.quality_score).slice(0, 3);

  return (
    <div className="space-y-6">
      <div className="grid gap-6 xl:grid-cols-[1.5fr_1fr]">
        <SectionCard title="Producer Leaderboard" subtitle="Quality score combines invalid rate, severity, repeated failures, and recovery behavior.">
          <div className="h-80">
            <ResponsiveContainer>
              <BarChart data={producers.map((producer) => ({ producer: producer.name, quality_score: producer.quality.quality_score }))}>
                <CartesianGrid stroke="#1e293b" />
                <XAxis dataKey="producer" stroke="#94a3b8" />
                <YAxis stroke="#94a3b8" domain={[0, 100]} />
                <Tooltip />
                <Bar dataKey="quality_score" fill="#22c55e" radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>
        <SectionCard title="Best and Worst Producers" subtitle="Who is consistently healthy versus who needs intervention first.">
          <div className="space-y-4 text-sm">
            <div>
              <p className="mb-2 font-medium text-emerald-300">Best</p>
              <div className="space-y-2">{best.map((item) => <div key={item.name} className="rounded-xl border border-slate-800 bg-slate-950/60 p-3"><p className="font-medium text-white">{item.name}</p><p className="text-slate-400">Score {item.quality.quality_score}</p></div>)}</div>
            </div>
            <div>
              <p className="mb-2 font-medium text-rose-300">Needs attention</p>
              <div className="space-y-2">{worst.map((item) => <div key={item.name} className="rounded-xl border border-slate-800 bg-slate-950/60 p-3"><p className="font-medium text-white">{item.name}</p><p className="text-slate-400">Score {item.quality.quality_score}</p></div>)}</div>
            </div>
          </div>
        </SectionCard>
      </div>

      <SectionCard title="Detailed Quality Breakdown" subtitle="Recent failures, top errors, and anomaly flags by producer.">
        <div className="space-y-4">
          {producers.map((producer) => (
            <div key={producer.name} className="rounded-2xl border border-slate-800 bg-slate-950/60 p-4">
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div>
                  <p className="font-semibold text-white">{producer.name}</p>
                  <p className="text-sm text-slate-400">{producer.owner_team} · {producer.service_tier}</p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge label={`score ${producer.quality.quality_score}`} tone={producer.quality.quality_score >= 90 ? "success" : producer.quality.quality_score >= 75 ? "warning" : "danger"} />
                  <Badge label={`${producer.quality.invalid_event_rate}% invalid`} tone="slate" />
                </div>
              </div>
              <div className="mt-4 grid gap-4 md:grid-cols-2 text-sm">
                <div>
                  <p className="text-slate-400">Top errors</p>
                  <ul className="mt-2 space-y-2 text-slate-300">{producer.quality.top_error_types?.map((item: any) => <li key={item.error}>{item.error} ({item.count})</li>)}</ul>
                </div>
                <div>
                  <p className="text-slate-400">Anomalies</p>
                  <ul className="mt-2 space-y-2 text-slate-300">{producer.quality.anomalies?.length ? producer.quality.anomalies.map((item: any) => <li key={item.type}>{item.message}</li>) : <li>No anomaly alerts.</li>}</ul>
                </div>
              </div>
            </div>
          ))}
        </div>
      </SectionCard>
    </div>
  );
}
