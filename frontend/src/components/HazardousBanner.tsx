import { AlertTriangle, ShieldAlert } from 'lucide-react';
import { formatCategorySlug } from '../utils/formatting';

interface HazardousBannerProps {
  hazardousWarning: boolean;
  cautionMessage: string | null;
  warning: string | null;
  hazardousCategoriesInTop3: string[];
  predictedIsHazardous: boolean;
}

export function HazardousBanner({
  hazardousWarning,
  cautionMessage,
  warning,
  hazardousCategoriesInTop3,
  predictedIsHazardous,
}: HazardousBannerProps) {
  const shouldRender =
    hazardousWarning ||
    predictedIsHazardous ||
    hazardousCategoriesInTop3.length > 0;

  if (!shouldRender) {
    return null;
  }

  const primaryMessage =
    cautionMessage?.trim() ||
    'Potential hazardous waste detected. Do not mix with regular household trash or recyclables.';

  const showSecondaryWarning =
    Boolean(warning?.trim()) && warning?.trim() !== primaryMessage;

  return (
    <div
      role="alert"
      data-testid="hazardous-banner"
      className="rounded-xl border-2 border-red-300 bg-gradient-to-br from-red-50 to-amber-50 p-4 text-red-950 shadow-sm"
    >
      <div className="flex items-start gap-3">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-red-600 text-white shadow-sm">
          {predictedIsHazardous ? (
            <ShieldAlert className="h-5 w-5" aria-hidden="true" />
          ) : (
            <AlertTriangle className="h-5 w-5" aria-hidden="true" />
          )}
        </div>

        <div className="min-w-0 flex-1 space-y-1.5">
          <p className="text-sm font-bold text-red-900">
            {predictedIsHazardous
              ? 'Hazardous Waste Caution — Special Disposal Required'
              : 'Hazardous Caution — Possible Hazardous Item Detected'}
          </p>

          <p className="text-sm leading-relaxed text-red-900/90">
            {primaryMessage}
          </p>

          {showSecondaryWarning && (
            <p className="rounded-lg border border-amber-300/80 bg-amber-100/70 px-3 py-2 text-xs font-medium text-amber-950">
              {warning}
            </p>
          )}

          {hazardousCategoriesInTop3.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5 pt-1">
              <span className="text-xs font-semibold text-red-800">
                Flagged in top matches:
              </span>
              {hazardousCategoriesInTop3.map((cat) => (
                <span
                  key={cat}
                  className="inline-flex items-center rounded-full bg-red-100 px-2.5 py-0.5 text-xs font-semibold text-red-900 ring-1 ring-inset ring-red-300"
                >
                  {formatCategorySlug(cat)}
                </span>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
