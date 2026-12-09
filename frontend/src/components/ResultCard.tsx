import { useState } from 'react';
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Cpu,
  HelpCircle,
  MapPin,
  ShieldCheck,
  Trash2,
} from 'lucide-react';
import type { PredictResponse } from '../types/waste';
import {
  getSafeHexColor,
  isLightHexColor,
  normalizeConfidencePercent,
} from '../utils/formatting';
import { ConfidenceBar } from './ConfidenceBar';
import { HazardousBanner } from './HazardousBanner';

interface ResultCardProps {
  result: PredictResponse;
  onRetake: () => void;
}

export function ResultCard({ result, onRetake }: ResultCardProps) {
  const [showTopPredictions, setShowTopPredictions] = useState(true);

  const safeHex = getSafeHexColor(result.bin?.hex);
  const lightSwatch = isLightHexColor(safeHex);

  const predictedIsHazardous =
    result.category.toLowerCase().includes('hazard') ||
    Boolean(result.top_predictions[0]?.is_hazardous);

  const flaggedHazardousCategories =
    result.hazardous_categories_in_top3.length > 0
      ? result.hazardous_categories_in_top3
      : result.top_predictions
          .filter((pred) => pred.is_hazardous)
          .map((pred) => pred.category_label || pred.category);

  const showHazardousBanner =
    result.hazardous_warning ||
    predictedIsHazardous ||
    flaggedHazardousCategories.length > 0;

  const showStandaloneWarning =
    !showHazardousBanner && Boolean(result.warning?.trim());

  const topThree = result.top_predictions.slice(0, 3);

  return (
    <article
      aria-label="Waste classification result"
      className="space-y-5 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6"
    >
      {/* Low confidence retake guidance */}
      {result.is_unsure && (
        <div
          role="status"
          data-testid="unsure-banner"
          className="rounded-xl border-2 border-amber-300 bg-amber-50 p-4 text-amber-950"
        >
          <div className="flex items-start gap-3">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-amber-500 text-white shadow-sm">
              <HelpCircle className="h-5 w-5" aria-hidden="true" />
            </div>
            <div className="min-w-0 flex-1">
              <h2 className="text-sm font-bold text-amber-950 sm:text-base">
                Unsure, please retake the photo
              </h2>
              {result.message && (
                <p className="mt-1 text-sm leading-relaxed text-amber-900">
                  {result.message}
                </p>
              )}
              <ul className="mt-2.5 list-disc space-y-1 pl-4 text-xs text-amber-900/90">
                <li>Use bright, even lighting without harsh shadows</li>
                <li>Center a single item clearly inside the frame</li>
                <li>Place the item on a plain, uncluttered background</li>
              </ul>
              <button
                type="button"
                onClick={onRetake}
                className="mt-3.5 inline-flex min-h-[42px] items-center justify-center gap-2 rounded-xl bg-amber-600 px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-amber-700 focus:outline-none focus:ring-2 focus:ring-amber-600/40"
              >
                <Camera className="h-4 w-4" aria-hidden="true" />
                Retake / Try Another Photo
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Hazardous warning banner (rendered if #1 is hazardous OR hazardous appears in top 3) */}
      <HazardousBanner
        hazardousWarning={result.hazardous_warning}
        cautionMessage={result.hazardous_caution_message}
        warning={result.warning}
        hazardousCategoriesInTop3={flaggedHazardousCategories}
        predictedIsHazardous={predictedIsHazardous}
      />

      {/* Non-hazardous note if backend supplied a warning */}
      {showStandaloneWarning && (
        <div
          role="note"
          className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50/70 p-3.5 text-sm text-amber-900"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" aria-hidden="true" />
          <p>{result.warning}</p>
        </div>
      )}

      {/* Category & Confidence header */}
      <div className="space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              {result.is_unsure ? 'Best Guess (Low Confidence)' : 'Detected Waste Category'}
            </p>
            <div className="mt-1 flex flex-wrap items-center gap-2">
              <h2
                className={`inline-flex items-center rounded-xl px-3 py-1 text-lg font-bold tracking-tight sm:text-xl ${
                  predictedIsHazardous
                    ? 'bg-red-50 text-red-900 ring-1 ring-inset ring-red-200'
                    : result.is_unsure
                      ? 'bg-amber-50 text-amber-900 ring-1 ring-inset ring-amber-200'
                      : 'bg-emerald-50 text-emerald-950 ring-1 ring-inset ring-emerald-200'
                }`}
              >
                {result.category_label}
              </h2>
              {predictedIsHazardous && (
                <span className="inline-flex items-center rounded-full bg-red-600 px-2.5 py-0.5 text-xs font-semibold text-white">
                  Hazardous
                </span>
              )}
              {result.is_unsure && (
                <span className="inline-flex items-center rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-semibold text-amber-900 ring-1 ring-inset ring-amber-300">
                  Needs clearer photo
                </span>
              )}
            </div>
          </div>

          <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700">
            <MapPin className="h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
            {result.region_name || result.region}
          </span>
        </div>

        <ConfidenceBar confidence={result.confidence} isUnsure={result.is_unsure} />
      </div>

      {/* Bin assignment card */}
      <div className="rounded-xl border border-slate-200 bg-slate-50/80 p-4">
        <div className="flex items-center gap-4">
          <div
            data-testid="bin-color-swatch"
            aria-label={`Bin color ${result.bin.color}`}
            className={`flex h-14 w-14 shrink-0 items-center justify-center rounded-xl shadow-sm ${
              lightSwatch ? 'border-2 border-slate-300' : 'border border-black/10'
            }`}
            style={{ backgroundColor: safeHex }}
          >
            <Trash2
              className={`h-6 w-6 ${lightSwatch ? 'text-slate-800' : 'text-white'}`}
              aria-hidden="true"
            />
          </div>

          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Recommended Bin
              </span>
              <span className="rounded-md bg-white px-2 py-0.5 text-xs font-semibold text-slate-700 ring-1 ring-inset ring-slate-200">
                {result.bin.color}
              </span>
            </div>
            <p className="mt-1 text-base font-bold text-slate-900 sm:text-lg">
              {result.bin.name}
            </p>
          </div>
        </div>
      </div>

      {/* Disposal steps */}
      <div>
        <h3 className="flex items-center gap-2 text-sm font-bold text-slate-900">
          <CheckCircle2 className="h-4 w-4 text-emerald-600" aria-hidden="true" />
          Disposal Steps
        </h3>
        {result.steps.length > 0 ? (
          <ol className="mt-3 space-y-2.5">
            {result.steps.map((step, index) => (
              <li
                key={`${index}-${step}`}
                className="flex items-start gap-3 rounded-xl border border-slate-100 bg-slate-50/50 px-3.5 py-2.5 text-sm leading-relaxed text-slate-700"
              >
                <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-emerald-600 text-xs font-bold text-white">
                  {index + 1}
                </span>
                <span className="pt-0.5">{step}</span>
              </li>
            ))}
          </ol>
        ) : (
          <p className="mt-2 text-sm text-slate-600">
            Follow local municipal collection guidelines for {result.category_label}.
          </p>
        )}
      </div>

      {/* Top 3 predictions breakdown */}
      {topThree.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-white">
          <button
            type="button"
            onClick={() => setShowTopPredictions((prev) => !prev)}
            aria-expanded={showTopPredictions}
            className="flex w-full items-center justify-between px-4 py-3 text-left text-sm font-semibold text-slate-800 transition hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-inset focus:ring-emerald-500/30"
          >
            <span>Top {topThree.length} Predictions</span>
            {showTopPredictions ? (
              <ChevronUp className="h-4 w-4 text-slate-500" aria-hidden="true" />
            ) : (
              <ChevronDown className="h-4 w-4 text-slate-500" aria-hidden="true" />
            )}
          </button>

          {showTopPredictions && (
            <ul className="divide-y divide-slate-100 border-t border-slate-100 px-4 py-1">
              {topThree.map((prediction, index) => {
                const pct = normalizeConfidencePercent(prediction.confidence);
                return (
                  <li
                    key={`${prediction.category}-${index}`}
                    className="space-y-1.5 py-2.5"
                  >
                    <div className="flex items-center justify-between gap-2 text-xs sm:text-sm">
                      <div className="flex min-w-0 items-center gap-2">
                        <span className="font-mono text-xs text-slate-400">
                          #{index + 1}
                        </span>
                        <span className="truncate font-semibold text-slate-800">
                          {prediction.category_label}
                        </span>
                        {prediction.is_hazardous && (
                          <span className="inline-flex shrink-0 items-center rounded-full bg-red-100 px-2 py-0.5 text-[11px] font-semibold text-red-800">
                            Hazardous
                          </span>
                        )}
                      </div>
                      <span className="shrink-0 tabular-nums font-semibold text-slate-700">
                        {pct}%
                      </span>
                    </div>
                    <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
                      <div
                        className={`h-full rounded-full ${
                          prediction.is_hazardous ? 'bg-red-500' : 'bg-emerald-500'
                        }`}
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      )}

      {/* Privacy & model metadata */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 text-[11px] text-slate-500">
        <span className="inline-flex items-center gap-1">
          <ShieldCheck className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
          {result.privacy.exif_stripped ? 'EXIF stripped' : 'Processed in memory'} •{' '}
          {result.privacy.image_stored ? 'Stored' : 'Never stored'}
        </span>
        <span className="inline-flex items-center gap-1 tabular-nums">
          <Cpu className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
          {result.model.backend} • {Math.round(result.model.inference_ms)} ms
        </span>
      </div>

      {/* Primary retake / scan another CTA */}
      <button
        type="button"
        onClick={onRetake}
        className="flex min-h-[48px] w-full items-center justify-center gap-2 rounded-xl bg-slate-900 px-5 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-slate-800 active:scale-[0.99] focus:outline-none focus:ring-2 focus:ring-slate-900/30"
      >
        <Camera className="h-4 w-4" aria-hidden="true" />
        Scan Another Item / Retake
      </button>
    </article>
  );
}
