import { useCallback, useEffect, useRef, useState } from 'react';
import { AlertCircle, Camera, Loader2, X } from 'lucide-react';

interface CameraModalProps {
  isOpen: boolean;
  onClose: () => void;
  onCapture: (file: File) => void;
}

export function CameraModal({ isOpen, onClose, onCapture }: CameraModalProps) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const streamRef = useRef<MediaStream | null>(null);

  const [isStarting, setIsStarting] = useState(false);
  const [isReady, setIsReady] = useState(false);
  const [cameraError, setCameraError] = useState<string | null>(null);

  const stopTracks = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    setIsReady(false);
  }, []);

  const handleClose = useCallback(() => {
    stopTracks();
    onClose();
  }, [onClose, stopTracks]);

  useEffect(() => {
    if (!isOpen) {
      stopTracks();
      setCameraError(null);
      return;
    }

    let cancelled = false;

    async function startCamera() {
      if (!navigator.mediaDevices?.getUserMedia) {
        setCameraError('Live camera is not supported in this browser. Please use Upload Photo instead.');
        return;
      }

      setIsStarting(true);
      setCameraError(null);
      setIsReady(false);

      try {
        let stream: MediaStream;
        try {
          stream = await navigator.mediaDevices.getUserMedia({
            video: { facingMode: 'environment' },
            audio: false,
          });
        } catch (err) {
          // Fallback to default camera on devices without a rear-facing camera constraint match
          if (
            err instanceof DOMException &&
            (err.name === 'OverconstrainedError' || err.name === 'NotFoundError')
          ) {
            stream = await navigator.mediaDevices.getUserMedia({
              video: true,
              audio: false,
            });
          } else {
            throw err;
          }
        }

        if (cancelled) {
          stream.getTracks().forEach((track) => track.stop());
          return;
        }

        streamRef.current = stream;
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
        }
      } catch (err) {
        if (cancelled) return;
        if (err instanceof DOMException && err.name === 'NotAllowedError') {
          setCameraError(
            'Camera permission was denied. Please allow camera access in browser settings or use Upload Photo.',
          );
        } else if (err instanceof DOMException && err.name === 'NotFoundError') {
          setCameraError('No camera device was found on this device. Use Upload Photo instead.');
        } else {
          setCameraError('Unable to access the camera right now. Please try Upload Photo instead.');
        }
      } finally {
        if (!cancelled) {
          setIsStarting(false);
        }
      }
    }

    void startCamera();

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        handleClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);

    return () => {
      cancelled = true;
      window.removeEventListener('keydown', handleKeyDown);
      stopTracks();
    };
  }, [handleClose, isOpen, stopTracks]);

  const handleCapturePhoto = () => {
    const video = videoRef.current;
    const canvas = canvasRef.current;
    if (!video || !canvas || !isReady) return;

    const width = video.videoWidth || 1280;
    const height = video.videoHeight || 720;
    canvas.width = width;
    canvas.height = height;

    const ctx = canvas.getContext('2d');
    if (!ctx) {
      setCameraError('Could not capture photo frame. Please try Upload Photo.');
      return;
    }

    ctx.drawImage(video, 0, 0, width, height);
    canvas.toBlob(
      (blob) => {
        if (!blob) {
          setCameraError('Failed to encode captured frame. Please retry.');
          return;
        }
        const capturedFile = new File([blob], `waste-scan-${Date.now()}.jpg`, {
          type: 'image/jpeg',
        });
        stopTracks();
        onCapture(capturedFile);
      },
      'image/jpeg',
      0.92,
    );
  };

  if (!isOpen) {
    return null;
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/75 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="camera-modal-title"
    >
      <div className="w-full max-w-lg overflow-hidden rounded-2xl bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
          <h2 id="camera-modal-title" className="text-base font-bold text-slate-900">
            Live Camera Scanner
          </h2>
          <button
            type="button"
            onClick={handleClose}
            aria-label="Close camera modal"
            className="inline-flex h-9 w-9 items-center justify-center rounded-lg text-slate-500 transition hover:bg-slate-100 hover:text-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-500/40"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        <div className="relative aspect-[4/3] w-full bg-slate-950">
          {cameraError ? (
            <div className="flex h-full flex-col items-center justify-center p-6 text-center text-white">
              <AlertCircle className="h-10 w-10 text-amber-400" aria-hidden="true" />
              <p className="mt-3 text-sm leading-relaxed text-slate-200">{cameraError}</p>
            </div>
          ) : (
            <>
              <video
                ref={videoRef}
                autoPlay
                playsInline
                muted
                onLoadedMetadata={() => setIsReady(true)}
                onCanPlay={() => setIsReady(true)}
                className="h-full w-full object-cover"
              />
              {/* Subtle framing reticle */}
              <div className="pointer-events-none absolute inset-6 rounded-xl border-2 border-dashed border-white/45" />
              {(isStarting || !isReady) && (
                <div className="absolute inset-0 flex flex-col items-center justify-center bg-slate-950/60 text-white">
                  <Loader2 className="h-7 w-7 animate-spin text-emerald-400" aria-hidden="true" />
                  <p className="mt-2 text-xs font-medium text-slate-200">Starting camera...</p>
                </div>
              )}
            </>
          )}
          <canvas ref={canvasRef} className="hidden" />
        </div>

        <div className="flex items-center justify-between gap-3 border-t border-slate-200 bg-slate-50 px-4 py-3">
          <p className="text-xs text-slate-500">Center one item in good lighting</p>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleClose}
              className="min-h-[42px] rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            {!cameraError && (
              <button
                type="button"
                onClick={handleCapturePhoto}
                disabled={!isReady}
                className="inline-flex min-h-[42px] items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-50"
              >
                <Camera className="h-4 w-4" aria-hidden="true" />
                Capture
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
