import { useRef, useState, type ChangeEvent, type DragEvent } from 'react';
import { Camera, ImagePlus, Upload, Video } from 'lucide-react';
import { FILE_ACCEPT_ATTRIBUTE } from '../utils/validation';

interface UploadZoneProps {
  onFileSelect: (file: File) => void;
  onOpenLiveCamera: () => void;
  supportsLiveCamera: boolean;
  disabled?: boolean;
}

export function UploadZone({
  onFileSelect,
  onOpenLiveCamera,
  supportsLiveCamera,
  disabled = false,
}: UploadZoneProps) {
  const uploadInputRef = useRef<HTMLInputElement>(null);
  const cameraInputRef = useRef<HTMLInputElement>(null);
  const [isDragging, setIsDragging] = useState(false);

  const handleFileInputChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    // Reset input value so the user can re-pick the same file if needed
    event.target.value = '';
    if (file) {
      onFileSelect(file);
    }
  };

  const handleDragEnter = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    event.stopPropagation();
    if (!disabled) {
      setIsDragging(true);
    }
  };

  const handleDragOver = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    event.stopPropagation();
    if (!disabled && !isDragging) {
      setIsDragging(true);
    }
  };

  const handleDragLeave = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    event.stopPropagation();
    if (!event.currentTarget.contains(event.relatedTarget as Node | null)) {
      setIsDragging(false);
    }
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    event.stopPropagation();
    setIsDragging(false);
    if (disabled) return;

    const droppedFile = event.dataTransfer.files?.[0];
    if (droppedFile) {
      onFileSelect(droppedFile);
    }
  };

  return (
    <section aria-label="Upload or capture waste photo">
      <input
        ref={uploadInputRef}
        type="file"
        accept={FILE_ACCEPT_ATTRIBUTE}
        onChange={handleFileInputChange}
        className="sr-only"
        aria-label="Choose an image file from device"
        data-testid="upload-file-input"
      />
      <input
        ref={cameraInputRef}
        type="file"
        accept="image/*"
        capture="environment"
        onChange={handleFileInputChange}
        className="sr-only"
        aria-label="Take a photo using device camera"
        data-testid="camera-capture-input"
      />

      <div
        onDragEnter={handleDragEnter}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        className={`relative rounded-2xl border-2 border-dashed bg-white p-5 text-center shadow-sm transition sm:p-8 ${
          isDragging
            ? 'border-emerald-500 bg-emerald-50/70 ring-4 ring-emerald-500/15'
            : 'border-slate-300 hover:border-emerald-400'
        } ${disabled ? 'pointer-events-none opacity-60' : ''}`}
      >
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600 ring-1 ring-inset ring-emerald-600/15">
          <ImagePlus className="h-7 w-7" aria-hidden="true" />
        </div>

        <h2 className="mt-4 text-base font-bold text-slate-900 sm:text-lg">
          {isDragging ? 'Drop your photo here' : 'Snap or upload a waste item'}
        </h2>
        <p className="mx-auto mt-1 max-w-md text-sm text-slate-600">
          Identify recyclables, wet organics, e-waste, or hazardous items in seconds using your selected regional bin rules.
        </p>

        <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:justify-center">
          <button
            type="button"
            disabled={disabled}
            onClick={() => cameraInputRef.current?.click()}
            className="inline-flex min-h-[48px] items-center justify-center gap-2 rounded-xl bg-emerald-600 px-5 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-emerald-700 active:scale-[0.99] focus:outline-none focus:ring-2 focus:ring-emerald-500/40"
          >
            <Camera className="h-5 w-5" aria-hidden="true" />
            Take Photo
          </button>

          <button
            type="button"
            disabled={disabled}
            onClick={() => uploadInputRef.current?.click()}
            className="inline-flex min-h-[48px] items-center justify-center gap-2 rounded-xl border border-slate-300 bg-white px-5 py-3 text-sm font-semibold text-slate-800 shadow-sm transition hover:bg-slate-50 active:scale-[0.99] focus:outline-none focus:ring-2 focus:ring-emerald-500/30"
          >
            <Upload className="h-5 w-5 text-slate-600" aria-hidden="true" />
            Upload Photo
          </button>

          {supportsLiveCamera && (
            <button
              type="button"
              disabled={disabled}
              onClick={onOpenLiveCamera}
              className="inline-flex min-h-[48px] items-center justify-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50/70 px-4 py-3 text-sm font-semibold text-emerald-800 transition hover:bg-emerald-100/80 active:scale-[0.99] focus:outline-none focus:ring-2 focus:ring-emerald-500/30"
            >
              <Video className="h-5 w-5 text-emerald-700" aria-hidden="true" />
              Live Camera
            </button>
          )}
        </div>

        <p className="mt-5 text-xs text-slate-500">
          Drag &amp; drop an image here • JPEG, PNG, WebP, BMP, or GIF up to 10 MB
        </p>
      </div>
    </section>
  );
}
