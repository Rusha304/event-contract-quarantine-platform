import clsx from "clsx";

const toneMap = {
  success: "bg-emerald-500/15 text-emerald-300 ring-emerald-400/20",
  warning: "bg-amber-500/15 text-amber-300 ring-amber-400/20",
  danger: "bg-rose-500/15 text-rose-300 ring-rose-400/20",
  info: "bg-sky-500/15 text-sky-300 ring-sky-400/20",
  slate: "bg-slate-500/15 text-slate-300 ring-slate-400/20",
};

export function Badge({ label, tone = "slate" }: { label: string; tone?: keyof typeof toneMap }) {
  return (
    <span className={clsx("inline-flex items-center rounded-full px-2.5 py-1 text-xs font-medium ring-1", toneMap[tone])}>
      {label}
    </span>
  );
}
