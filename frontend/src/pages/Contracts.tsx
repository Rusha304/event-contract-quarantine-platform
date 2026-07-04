import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { getJson } from "../api/client";
import { Badge } from "../components/Badge";
import { EmptyState } from "../components/EmptyState";
import { SectionCard } from "../components/SectionCard";

export default function Contracts() {
  const query = useQuery({ queryKey: ["contracts"], queryFn: () => getJson<any[]>("/api/contracts") });
  if (query.isLoading) return <div className="text-slate-300">Loading contracts...</div>;
  if (query.isError) return <EmptyState title="Contracts unavailable" detail="The backend contract registry API could not be reached." />;
  const contracts = query.data ?? [];

  return (
    <SectionCard title="Contracts" subtitle="Versioned event schemas with ownership and activation state." action={<Link className="rounded-xl bg-brand-600 px-4 py-2 text-sm font-medium text-white" to="/contracts/new">Register contract</Link>}>
      <div className="overflow-x-auto">
        <table className="min-w-full text-left text-sm">
          <thead className="text-slate-400">
            <tr>
              <th className="pb-3">Event type</th>
              <th className="pb-3">Active version</th>
              <th className="pb-3">Owner team</th>
              <th className="pb-3">Compatibility</th>
              <th className="pb-3">Versions</th>
              <th className="pb-3">Last updated</th>
              <th className="pb-3">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {contracts.map((contract) => (
              <tr key={contract.event_type}>
                <td className="py-4 font-medium text-white">{contract.event_type}</td>
                <td className="py-4">{contract.active_version ?? "No active version"}</td>
                <td className="py-4">{contract.owner_team}</td>
                <td className="py-4"><Badge label={contract.compatibility_mode} tone="info" /></td>
                <td className="py-4">{contract.versions.length}</td>
                <td className="py-4 text-slate-400">{contract.last_updated}</td>
                <td className="py-4">
                  <Link className="text-brand-400 hover:text-brand-300" to={`/contracts/${contract.event_type}`}>View</Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </SectionCard>
  );
}
