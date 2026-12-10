import { Lock, Sparkles, BookOpenCheck, Users } from 'lucide-react';

export function Footer() {
  return (
    <footer className="mt-auto border-t border-slate-200/80 bg-white/70">
      <div className="mx-auto max-w-2xl px-4 py-5 text-center text-xs text-slate-500">
        <div className="flex flex-wrap items-center justify-center gap-x-4 gap-y-2 font-medium text-slate-600">
          <span className="inline-flex items-center gap-1.5">
            <Sparkles className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
            Open-source pretrained models
          </span>
          <span className="inline-flex items-center gap-1.5">
            <BookOpenCheck className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
            Hand-written disposal rules
          </span>
          <span className="inline-flex items-center gap-1.5">
            <Lock className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
            Zero image retention
          </span>
        </div>
        <p className="mt-2 text-[11px] leading-relaxed text-slate-500">
          Uploaded photos have EXIF metadata stripped in memory and are discarded immediately after classification.
          Always follow local municipal signage if rules differ in your neighborhood.
        </p>
        <div className="mt-3 inline-flex flex-wrap items-center justify-center gap-x-2 gap-y-1 rounded-full border border-slate-200 bg-slate-50 px-3.5 py-1.5 text-xs font-medium text-slate-700">
          <Users className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
          <span>
            Created by <strong className="font-semibold text-slate-900">Team Lead: Khonde Omita Suryakant</strong>
            {' '}•{' '}
            <strong className="font-semibold text-slate-900">Co-Lead: Sushmita</strong>
          </span>
        </div>
      </div>
    </footer>
  );
}
