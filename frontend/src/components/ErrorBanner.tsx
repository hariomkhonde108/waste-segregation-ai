import { AlertCircle, Clock, RefreshCw, RotateCcw, WifiOff } from 'lucide-react';
import type { ApiErrorKind } from '../types/waste';

interface ErrorBannerProps {
  message: string;
  kind?: ApiErrorKind;
  canRetry?: boolean;
  onRetry?: () => void;
  onReset: () => void;
}

function getErrorHeading(kind?: ApiErrorKind): string {
  switch (kind) {
    case 'network':
      return 'Connection Issue';
    case 'model_loading':
      return 'AI Model Warming Up';
    case 'payload_too_large':
      return 'Photo Exceeds Size Limit';
    case 'unsupported_media':
      return 'Unsupported Image Format';
    case 'validation':
    case 'bad_request':
      return 'Unable to Use This Photo';
    default:
      return 'Classification Failed';
  }
}

export function ErrorBanner({
  message,
  kind,
  canRetry = false,
  onRetry,
  onReset,
}: ErrorBannerProps) {
  const isModelLoading = kind === 'model_loading';
  const isNetwork = kind === 'network';

  return (
    <div
      role="alert"
      className={`rounded-2xl border p-4 shadow-sm sm:p-5 ${
        isModelLoading
          ? 'border-amber-300 bg-amber-50 text-amber-950'
          : 'border-rose-200 bg-rose-50 text-rose-950'
      }`}
    >
      <div className="flex items-start gap-3">
        <div
          className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${
            isModelLoading
              ? 'bg-amber-100 text-amber-700'
              : 'bg-rose-100 text-rose-700'
          }`}
        >
          {isNetwork ? (
            <WifiOff className="h-5 w-5" aria-hidden="true" />
          ) : isModelLoading ? (
            <Clock className="h-5 w-5" aria-hidden="true" />
          ) : (
            <AlertCircle className="h-5 w-5" aria-hidden="true" />
          )}
        </div>

        <div className="min-w-0 flex-1">
          <h2 className="text-sm font-bold sm:text-base">{getErrorHeading(kind)}</h2>
          <p className="mt-1 text-sm leading-relaxed opacity-90">{message}</p>

          <div className="mt-4 flex flex-wrap gap-2.5">
            {canRetry && onRetry && (
              <button
                type="button"
                onClick={onRetry}
                className="inline-flex min-h-[42px] items-center justify-center gap-2 rounded-xl bg-slate-900 px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-slate-900/30"
              >
                <RefreshCw className="h-4 w-4" aria-hidden="true" />
                Retry Analysis
              </button>
            )}
            <button
              type="button"
              onClick={onReset}
              className="inline-flex min-h-[42px] items-center justify-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 shadow-sm transition hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-emerald-500/30"
            >
              <RotateCcw className="h-4 w-4" aria-hidden="true" />
              Choose Another Photo
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
