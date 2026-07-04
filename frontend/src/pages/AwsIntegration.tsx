import { useQuery } from "@tanstack/react-query";
import { getJson } from "../api/client";
import { Badge } from "../components/Badge";
import { EmptyState } from "../components/EmptyState";
import { JsonBlock } from "../components/JsonBlock";
import { SectionCard } from "../components/SectionCard";

export default function AwsIntegration() {
  const awsQuery = useQuery({ queryKey: ["aws-health"], queryFn: () => getJson<any>("/api/aws/health") });
  const sqsQuery = useQuery({ queryKey: ["aws-sqs-depth"], queryFn: () => getJson<any>("/api/aws/sqs/quarantine-depth") });

  if (awsQuery.isLoading) return <div className="text-slate-300">Loading AWS integration status...</div>;
  if (awsQuery.isError) return <EmptyState title="AWS integration unavailable" detail="The LocalStack-backed AWS health endpoints could not be reached." />;

  const data = awsQuery.data;
  return (
    <div className="grid gap-6 xl:grid-cols-[1fr_1fr]">
      <SectionCard title="LocalStack AWS Status" subtitle="S3, SQS, and CloudWatch health checks used by the local demo.">
        <div className="space-y-4 text-sm">
          <div className="flex items-center gap-2"><Badge label={data.ok ? "healthy" : "degraded"} tone={data.ok ? "success" : "warning"} /><span className="text-slate-300">Overall AWS integration status</span></div>
          <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4"><p className="text-slate-400">S3 bucket</p><p className="mt-1 text-white">{data.s3.bucket ?? data.s3.error}</p></div>
          <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4"><p className="text-slate-400">SQS quarantine depth</p><p className="mt-1 text-white">{sqsQuery.data?.depth ?? 0}</p></div>
          <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4"><p className="text-slate-400">CloudWatch namespace</p><p className="mt-1 text-white">{data.cloudwatch.namespace ?? data.cloudwatch.error}</p></div>
        </div>
      </SectionCard>
      <SectionCard title="Raw AWS Health Payload" subtitle="Useful for troubleshooting LocalStack resource initialization.">
        <JsonBlock value={data} />
      </SectionCard>
    </div>
  );
}
