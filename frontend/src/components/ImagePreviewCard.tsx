import { Loader2, RotateCcw } from 'lucide-react';
import { formatFileSize } from '../utils/validation';

interface ImagePreviewCardProps {
  previewUrl: string;
  fileName: string;
  fileSize: number;
  isLoading: boolean;
  onRetake: () => void;
}

export function ImagePreviewCard({
  previewUrl,
  fileName,
  fileSize,
  isLoading,
  onRetake,
}: ImagePreviewCardProps) {
  return (
    <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className="flex items-center justify-between gap-3 border-b border-slate-100 px-4 py-2.5">
        <div className="min-w-0">
          <p className="truncate text-xs font-semibold text-slate-800">{fileName}</p>
          <p className="text-[11px] text-slate-500">{formatFileSize(fileSize)}</p>
        </div>

        {!isLoading && (
          <button
            type="button"
            onClick={onRetake}
            className="inline-flex min-h-[36px] shrink-0 items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-emerald-500/30"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            New Photo
          </button>
        )}
      </div>

      <div className="relative flex max-h-80 min-h-[12rem] w-full items-center justify-center overflow-hidden bg-slate-100">
        <img
          src={previewUrl}
          alt="Selected waste item preview"
          className="max-h-80 w-full object-contain"
        />

        {isLoading && (
          <div
            aria-live="polite"
            className="absolute inset-0 flex flex-col items-center justify-center bg-slate-950/55 px-4 text-center text-white backdrop-blur-[2px]"
          >
            <div className="pointer-events-none absolute inset-x-0 top-0 h-16 animate-scan bg-gradient-to-b from-transparent via-emerald-400/30 to-transparent" />
            <div className="relative flex flex-col items-center">
              <Loader2 className="h-8 w-8 animate-spin text-emerald-300" aria-hidden="true" />
              <p className="mt-2.5 text-sm font-semibold tracking-tight">
                Analyzing waste item...
              </p>
              <p className="mt-0.5 text-xs text-slate-200">
                Stripping EXIF metadata &amp; checking bin rules
              </p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
