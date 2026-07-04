import { useQuery } from "@tanstack/react-query";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis, Bar, BarChart } from "recharts";
import { getJson } from "../api/client";
import { EmptyState } from "../components/EmptyState";
import { SectionCard } from "../components/SectionCard";
import { StatCard } from "../components/StatCard";

export default function Dashboard() {
  const summaryQuery = useQuery({ queryKey: ["dashboard-summary"], queryFn: () => getJson<any>("/api/dashboard/summary") });
  const trendsQuery = useQuery({ queryKey: ["dashboard-trends"], queryFn: () => getJson<any>("/api/dashboard/trends") });
  const activityQuery = useQuery({ queryKey: ["dashboard-activity"], queryFn: () => getJson<any>("/api/dashboard/recent-activity") });

  if (summaryQuery.isLoading) return <div className="text-slate-300">Loading dashboard...</div>;
  if (summaryQuery.isError) return <EmptyState title="Dashboard unavailable" detail="The backend summary API could not be reached." />;

  const summary = summaryQuery.data;
  const trends = trendsQuery.data ?? { event_validation_trend: [], producer_quality_trend: [] };
  const activity = activityQuery.data ?? [];

  return (
    <div className="space-y-6">
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-5">
        <StatCard label="Total events today" value={summary.total_events} />
        <StatCard label="Valid events" value={summary.valid_events} />
        <StatCard label="Quarantined events" value={summary.quarantined_events} />
        <StatCard label="Validation success rate" value={`${summary.validation_success_rate}%`} />
        <StatCard label="Active contracts" value={summary.active_contracts} />
      </div>

      <div className="grid gap-6 xl:grid-cols-[2fr_1fr]">
        <SectionCard title="Validation Trend" subtitle="Recent valid versus invalid event flow.">
          <div className="h-80">
            <ResponsiveContainer>
              <AreaChart data={trends.event_validation_trend}>
                <CartesianGrid stroke="#1e293b" />
                <XAxis dataKey="bucket" stroke="#94a3b8" />
                <YAxis stroke="#94a3b8" />
                <Tooltip />
                <Area type="monotone" dataKey="valid" stroke="#22c55e" fill="#22c55e33" />
                <Area type="monotone" dataKey="invalid" stroke="#f43f5e" fill="#f43f5e33" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>
        <SectionCard title="Platform Signals" subtitle="The highest-signal issues to act on first.">
          <div className="space-y-4 text-sm text-slate-300">
            <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-4">
              <p className="text-slate-400">Top failing producer</p>
              <p className="mt-1 text-lg font-semibold text-white">{summary.top_failing_producer ?? "No producer failures"}</p>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-4">
              <p className="text-slate-400">Most common validation error</p>
              <p className="mt-1 text-lg font-semibold text-white">{summary.most_common_validation_error ?? "None"}</p>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-4">
              <p className="text-slate-400">SQS quarantine depth</p>
              <p className="mt-1 text-lg font-semibold text-white">{summary.sqs_quarantine_depth}</p>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-4">
              <p className="text-slate-400">S3 reports generated</p>
              <p className="mt-1 text-lg font-semibold text-white">{summary.s3_reports_generated}</p>
            </div>
          </div>
        </SectionCard>
      </div>

      <div className="grid gap-6 xl:grid-cols-[1.3fr_1fr]">
        <SectionCard title="Recent Activity" subtitle="Plain-English event processing outcomes.">
          <div className="space-y-3">
            {activity.length === 0 ? (
              <EmptyState title="No validation activity yet" detail="Send a sample event from the Event Demo page to populate activity." />
            ) : (
              activity.map((item: any) => (
                <div key={`${item.title}-${item.created_at}`} className="rounded-xl border border-slate-800 bg-slate-950/60 px-4 py-3">
                  <div className="flex items-center justify-between gap-4">
                    <div>
                      <p className="font-medium text-white">{item.title}</p>
                      <p className="text-sm text-slate-400">{item.created_at}</p>
                    </div>
                    <p className={`text-sm font-medium ${item.status === "valid" ? "text-emerald-300" : "text-rose-300"}`}>{item.status}</p>
                  </div>
                </div>
              ))
            )}
          </div>
        </SectionCard>
        <SectionCard title="Producer Quality Trend" subtitle="Latest producer quality snapshot by service.">
          <div className="h-80">
            <ResponsiveContainer>
              <BarChart data={trends.producer_quality_trend}>
                <CartesianGrid stroke="#1e293b" />
                <XAxis dataKey="producer" stroke="#94a3b8" />
                <YAxis stroke="#94a3b8" domain={[0, 100]} />
                <Tooltip />
                <Bar dataKey="quality_score" fill="#38bdf8" radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>
      </div>
    </div>
  );
}
