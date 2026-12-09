export function LoadingSkeleton() {
  return (
    <div
      aria-busy="true"
      aria-label="Analyzing waste photo"
      className="animate-pulse space-y-5 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6"
    >
      <div className="space-y-2.5">
        <div className="h-4 w-28 rounded-full bg-slate-200" />
        <div className="h-7 w-52 rounded-lg bg-slate-200" />
      </div>

      <div className="space-y-2">
        <div className="flex justify-between">
          <div className="h-3 w-24 rounded bg-slate-200" />
          <div className="h-3 w-10 rounded bg-slate-200" />
        </div>
        <div className="h-2.5 w-full rounded-full bg-slate-200" />
      </div>

      <div className="flex items-center gap-4 rounded-xl border border-slate-100 bg-slate-50 p-4">
        <div className="h-12 w-12 shrink-0 rounded-xl bg-slate-200" />
        <div className="flex-1 space-y-2">
          <div className="h-4 w-36 rounded bg-slate-200" />
          <div className="h-3 w-28 rounded bg-slate-200" />
        </div>
      </div>

      <div className="space-y-2.5">
        <div className="h-4 w-32 rounded bg-slate-200" />
        <div className="h-4 w-full rounded bg-slate-200" />
        <div className="h-4 w-11/12 rounded bg-slate-200" />
        <div className="h-4 w-4/5 rounded bg-slate-200" />
      </div>
    </div>
  );
}
