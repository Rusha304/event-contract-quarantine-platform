import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { getJson, postJson } from "../api/client";
import { Badge } from "../components/Badge";
import { EmptyState } from "../components/EmptyState";
import { SectionCard } from "../components/SectionCard";

export default function Reports() {
  const queryClient = useQueryClient();
  const query = useQuery({ queryKey: ["reports"], queryFn: () => getJson<any[]>("/api/reports") });
  const [reportType, setReportType] = useState("quarantine-summary");
  const [reportFormat, setReportFormat] = useState("html");

  const generate = async () => {
    await postJson("/api/reports/generate", { type: reportType, format: reportFormat });
    await queryClient.invalidateQueries({ queryKey: ["reports"] });
  };

  if (query.isLoading) return <div className="text-slate-300">Loading reports...</div>;
  if (query.isError) return <EmptyState title="Reports unavailable" detail="The backend report APIs could not be reached." />;
  const reports = query.data ?? [];

  return (
    <div className="space-y-6">
      <SectionCard title="Generate Report" subtitle="Create a JSON, Markdown, or HTML artifact and upload it to S3-compatible storage.">
        <div className="grid gap-4 md:grid-cols-3">
          <input className="rounded-xl border border-slate-800 bg-slate-950 px-3 py-2 text-sm text-white" value={reportType} onChange={(event) => setReportType(event.target.value)} />
          <select className="rounded-xl border border-slate-800 bg-slate-950 px-3 py-2 text-sm text-white" value={reportFormat} onChange={(event) => setReportFormat(event.target.value)}>
            <option value="json">json</option>
            <option value="markdown">markdown</option>
            <option value="html">html</option>
          </select>
          <button className="rounded-xl bg-brand-600 px-4 py-2 text-sm font-medium text-white" onClick={generate}>Generate and upload</button>
        </div>
      </SectionCard>

      <SectionCard title="Generated Reports" subtitle="Stored locally and uploaded to LocalStack S3 or real AWS S3 when configured.">
        {reports.length === 0 ? (
          <EmptyState title="No reports generated yet" detail="Generate a report to inspect S3 object keys and downloadable artifacts." />
        ) : (
          <div className="space-y-4">
            {reports.map((report) => (
              <div key={report.id} className="rounded-2xl border border-slate-800 bg-slate-950/60 p-4">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <p className="font-semibold text-white">{report.title}</p>
                    <p className="mt-1 text-sm text-slate-400">{report.generated_at}</p>
                    <p className="mt-2 text-sm text-slate-300">{report.s3_key}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge label={report.report_type} tone="info" />
                    <Badge label={report.format} tone="slate" />
                    <a className="rounded-xl border border-slate-700 px-3 py-2 text-sm text-slate-200" href={`${import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000"}/api/reports/${report.id}/download-url`} target="_blank">View download URL</a>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </SectionCard>
    </div>
  );
}
