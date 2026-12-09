import { Globe, Recycle, ShieldCheck } from 'lucide-react';
import type { RegionOption } from '../types/waste';

interface HeaderProps {
  regions: RegionOption[];
  selectedRegion: string;
  onRegionChange: (regionId: string) => void;
  disabled?: boolean;
  modelStatus?: 'ready' | 'loading' | 'offline' | 'unknown';
}

export function Header({
  regions,
  selectedRegion,
  onRegionChange,
  disabled = false,
  modelStatus = 'unknown',
}: HeaderProps) {
  const activeRegion =
    regions.find((region) => region.id === selectedRegion) ?? regions[0];

  return (
    <header className="border-b border-slate-200/80 bg-white/95 backdrop-blur supports-[backdrop-filter]:bg-white/80">
      <div className="mx-auto max-w-2xl px-4 py-4 sm:py-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-emerald-600 text-white shadow-sm">
              <Recycle className="h-6 w-6" aria-hidden="true" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-lg font-bold tracking-tight text-slate-900 sm:text-xl">
                  Waste Segregation AI
                </h1>
                {modelStatus === 'ready' && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700 ring-1 ring-inset ring-emerald-600/20">
                    <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" aria-hidden="true" />
                    AI Ready
                  </span>
                )}
                {modelStatus === 'loading' && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-700 ring-1 ring-inset ring-amber-600/20">
                    <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-amber-500" aria-hidden="true" />
                    Warming up
                  </span>
                )}
              </div>
              <p className="text-xs text-slate-600 sm:text-sm">
                Instant bin color &amp; safe disposal guidance
              </p>
            </div>
          </div>

          <div
            className="inline-flex w-fit items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50/80 px-3 py-1 text-xs font-medium text-emerald-800"
            title="Image metadata is stripped in memory and photos are never stored."
          >
            <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-emerald-600" aria-hidden="true" />
            <span>EXIF stripped • Not stored</span>
          </div>
        </div>

        <div className="mt-4 flex flex-col gap-1.5 rounded-xl border border-slate-200 bg-slate-50/80 p-3 sm:flex-row sm:items-center sm:justify-between sm:gap-4">
          <div className="flex items-start gap-2 sm:items-center">
            <Globe className="mt-0.5 h-4 w-4 shrink-0 text-slate-500 sm:mt-0" aria-hidden="true" />
            <div className="min-w-0">
              <label
                htmlFor="region-select"
                className="block text-xs font-semibold uppercase tracking-wide text-slate-700"
              >
                Disposal Region Scheme
              </label>
              {activeRegion?.description && (
                <p className="truncate text-xs text-slate-500" title={activeRegion.description}>
                  {activeRegion.description}
                </p>
              )}
            </div>
          </div>

          <select
            id="region-select"
            value={selectedRegion}
            onChange={(e) => onRegionChange(e.target.value)}
            disabled={disabled}
            aria-label="Disposal Region Scheme"
            className="min-h-[40px] w-full shrink-0 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-800 shadow-sm transition focus:border-emerald-500 focus:outline-none focus:ring-2 focus:ring-emerald-500/30 disabled:cursor-not-allowed disabled:opacity-60 sm:w-56"
          >
            {regions.map((region) => (
              <option key={region.id} value={region.id}>
                {region.name}
              </option>
            ))}
          </select>
        </div>
      </div>
    </header>
  );
}
