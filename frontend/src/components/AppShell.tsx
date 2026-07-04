import { ShieldCheck, FileJson, Inbox, Activity, BarChart3, Boxes, Cloud, FileClock, Settings2, FlaskConical, ScrollText } from "lucide-react";
import { NavLink, Outlet } from "react-router-dom";

type NavItem = {
  to: string;
  label: string;
  Icon: typeof ShieldCheck;
};

const nav: NavItem[] = [
  { to: "/", label: "Dashboard", Icon: ShieldCheck },
  { to: "/contracts", label: "Contracts", Icon: FileJson },
  { to: "/contracts/new", label: "Register Contract", Icon: Boxes },
  { to: "/ingestion", label: "Event Demo", Icon: FlaskConical },
  { to: "/quarantine", label: "Quarantine", Icon: Inbox },
  { to: "/producers", label: "Producer Quality", Icon: BarChart3 },
  { to: "/compatibility", label: "Compatibility", Icon: ScrollText },
  { to: "/reports", label: "Reports", Icon: FileClock },
  { to: "/aws", label: "AWS", Icon: Cloud },
  { to: "/settings", label: "Settings", Icon: Settings2 },
];

export function AppShell() {
  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <div className="mx-auto flex min-h-screen max-w-[1600px]">
        <aside className="hidden w-72 flex-col border-r border-slate-800 bg-slate-950/90 p-6 lg:flex">
          <div className="mb-8">
            <p className="text-xs uppercase tracking-[0.3em] text-brand-500">Platform Guardrail</p>
            <h1 className="mt-3 text-2xl font-semibold text-white">Event Contract Guardian</h1>
            <p className="mt-2 text-sm text-slate-400">Protect downstream systems from malformed events and unsafe schema changes.</p>
          </div>
          <nav className="space-y-2">
            {nav.map(({ to, label, Icon }) => (
              <NavLink
                key={to}
                to={to}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-xl px-4 py-3 text-sm transition ${isActive ? "bg-brand-500/15 text-brand-200" : "text-slate-300 hover:bg-slate-900 hover:text-white"}`
                }
              >
                <Icon className="h-4 w-4" />
                {label}
              </NavLink>
            ))}
          </nav>
        </aside>
        <main className="flex-1">
          <header className="border-b border-slate-800 bg-slate-950/70 px-6 py-5 backdrop-blur">
            <div className="flex items-center justify-between gap-4">
              <div>
                <p className="text-sm text-brand-400">Developer Data Platform</p>
                <h2 className="text-xl font-semibold text-white">Contract registry, quarantine, replay, and quality analytics</h2>
              </div>
              <div className="flex items-center gap-2 rounded-full border border-slate-800 bg-slate-900 px-4 py-2 text-sm text-slate-300">
                <Activity className="h-4 w-4 text-emerald-400" />
                Local demo mode
              </div>
            </div>
          </header>
          <div className="px-6 py-6">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
