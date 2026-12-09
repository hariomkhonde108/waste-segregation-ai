import {
  getConfidenceLabel,
  getConfidenceTone,
  normalizeConfidencePercent,
  type ConfidenceTone,
} from '../utils/formatting';

interface ConfidenceBarProps {
  confidence: number;
  isUnsure?: boolean;
  label?: string;
  showToneBadge?: boolean;
  compact?: boolean;
}

const TONE_STYLES: Record<
  ConfidenceTone,
  { bar: string; text: string; badge: string }
> = {
  high: {
    bar: 'bg-emerald-600',
    text: 'text-emerald-700',
    badge: 'bg-emerald-50 text-emerald-800 ring-emerald-600/20',
  },
  medium: {
    bar: 'bg-amber-500',
    text: 'text-amber-700',
    badge: 'bg-amber-50 text-amber-800 ring-amber-600/20',
  },
  low: {
    bar: 'bg-rose-500',
    text: 'text-rose-700',
    badge: 'bg-rose-50 text-rose-800 ring-rose-600/20',
  },
};

export function ConfidenceBar({
  confidence,
  isUnsure = false,
  label = 'Confidence',
  showToneBadge = true,
  compact = false,
}: ConfidenceBarProps) {
  const percent = normalizeConfidencePercent(confidence);
  const tone = getConfidenceTone(percent, isUnsure);
  const toneLabel = getConfidenceLabel(percent, isUnsure);
  const styles = TONE_STYLES[tone];

  return (
    <div className={compact ? 'space-y-1' : 'space-y-2'}>
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span
            className={
              compact
                ? 'text-xs font-medium text-slate-600'
                : 'text-xs font-semibold uppercase tracking-wide text-slate-500'
            }
          >
            {label}
          </span>
          {showToneBadge && (
            <span
              className={`inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-semibold ring-1 ring-inset ${styles.badge}`}
            >
              {toneLabel}
            </span>
          )}
        </div>
        <span
          className={`tabular-nums font-bold ${
            compact ? 'text-xs' : 'text-sm'
          } ${styles.text}`}
        >
          {percent}%
        </span>
      </div>

      <div
        className={`w-full overflow-hidden rounded-full bg-slate-200/80 ${
          compact ? 'h-1.5' : 'h-2.5'
        }`}
        role="progressbar"
        aria-label={label}
        aria-valuenow={percent}
        aria-valuemin={0}
        aria-valuemax={100}
        data-tone={tone}
      >
        <div
          className={`h-full rounded-full transition-all duration-500 ease-out ${styles.bar}`}
          style={{ width: `${percent}%` }}
        />
      </div>
    </div>
  );
}
