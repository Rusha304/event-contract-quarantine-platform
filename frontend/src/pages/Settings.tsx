import { SectionCard } from "../components/SectionCard";

const commands = [
  "make setup",
  "make infra-up",
  "make db-migrate",
  "make init-aws-local",
  "make seed",
  "make dev",
];

const cliExamples = [
  "event-guardian send-event --file examples/events/valid/order_created_valid.json --producer order-service",
  "event-guardian compatibility --old examples/contracts/order_created_v1.json --new examples/contracts/order_created_v2_breaking.json",
  "event-guardian report generate --type quarantine-summary",
  "event-guardian aws inspect-sqs",
];

export default function Settings() {
  return (
    <div className="grid gap-6 xl:grid-cols-2">
      <SectionCard title="Run Commands" subtitle="Default local workflow for backend, frontend, and infrastructure.">
        <pre className="rounded-2xl border border-slate-800 bg-slate-950 p-4 text-sm text-slate-200">{commands.join("\\n")}</pre>
      </SectionCard>
      <SectionCard title="CLI Examples" subtitle="Common developer and operator commands.">
        <pre className="rounded-2xl border border-slate-800 bg-slate-950 p-4 text-sm text-slate-200">{cliExamples.join("\\n")}</pre>
      </SectionCard>
      <SectionCard title="Platform Notes" subtitle="How to interpret platform decisions.">
        <ul className="space-y-3 text-sm text-slate-300">
          <li>Validation is deterministic and driven by JSON Schema plus explicit compatibility rules.</li>
          <li>AWS integration is first-class in local development through LocalStack, not just future documentation.</li>
          <li>Replay is blocked until the corrected payload fully passes revalidation.</li>
        </ul>
      </SectionCard>
      <SectionCard title="API Docs" subtitle="FastAPI serves interactive API docs when the backend is running.">
        <a className="text-brand-400 hover:text-brand-300" href="http://localhost:8000/docs" target="_blank">Open backend docs</a>
      </SectionCard>
    </div>
  );
}
