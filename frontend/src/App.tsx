import { useCallback, useEffect, useRef, useState } from 'react';
import {
  fetchHealth,
  fetchRegions,
  isAbortError,
  predictWaste,
  WasteApiError,
} from './api/wasteApi';
import { CameraModal } from './components/CameraModal';
import { ErrorBanner } from './components/ErrorBanner';
import { Footer } from './components/Footer';
import { Header } from './components/Header';
import { ImagePreviewCard } from './components/ImagePreviewCard';
import { LoadingSkeleton } from './components/LoadingSkeleton';
import { ResultCard } from './components/ResultCard';
import { UploadZone } from './components/UploadZone';
import {
  DEFAULT_REGION_ID,
  FALLBACK_REGIONS,
  type ApiErrorKind,
  type PredictResponse,
  type RegionOption,
} from './types/waste';
import { validateImageFile } from './utils/validation';

interface UiErrorState {
  message: string;
  kind?: ApiErrorKind;
  retryable: boolean;
}

export function App() {
  const [regions, setRegions] = useState<RegionOption[]>(FALLBACK_REGIONS);
  const [selectedRegion, setSelectedRegion] = useState<string>(DEFAULT_REGION_ID);
  const [modelStatus, setModelStatus] = useState<'ready' | 'loading' | 'offline' | 'unknown'>('unknown');

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [result, setResult] = useState<PredictResponse | null>(null);
  const [error, setError] = useState<UiErrorState | null>(null);
  const [isCameraOpen, setIsCameraOpen] = useState(false);

  const predictAbortRef = useRef<AbortController | null>(null);
  const requestIdRef = useRef(0);

  const supportsLiveCamera =
    typeof navigator !== 'undefined' && Boolean(navigator.mediaDevices?.getUserMedia);

  // Load regional schemes & backend health on initial mount with graceful fallbacks.
  useEffect(() => {
    const controller = new AbortController();

    async function loadInitialMetadata() {
      const [regionsResult, healthResult] = await Promise.allSettled([
        fetchRegions(controller.signal),
        fetchHealth(controller.signal),
      ]);

      if (controller.signal.aborted) return;

      if (regionsResult.status === 'fulfilled' && regionsResult.value.regions.length > 0) {
        const fetchedRegions = regionsResult.value.regions;
        setRegions(fetchedRegions);

        const hasDefaultIndia = fetchedRegions.some((r) => r.id === DEFAULT_REGION_ID);
        if (!hasDefaultIndia && regionsResult.value.default_region) {
          setSelectedRegion(regionsResult.value.default_region);
        }
      }

      if (healthResult.status === 'fulfilled') {
        const health = healthResult.value;
        setModelStatus(health.model_loaded ? 'ready' : 'loading');
      } else {
        setModelStatus('offline');
      }
    }

    void loadInitialMetadata();

    return () => {
      controller.abort();
    };
  }, []);

  // Create and clean up object URL whenever selectedFile changes.
  useEffect(() => {
    if (!selectedFile || typeof URL.createObjectURL !== 'function') {
      setPreviewUrl(null);
      return;
    }

    const objectUrl = URL.createObjectURL(selectedFile);
    setPreviewUrl(objectUrl);

    return () => {
      if (typeof URL.revokeObjectURL === 'function') {
        URL.revokeObjectURL(objectUrl);
      }
    };
  }, [selectedFile]);

  // Abort any running prediction on unmount.
  useEffect(() => {
    return () => {
      predictAbortRef.current?.abort();
    };
  }, []);

  const runPrediction = useCallback(async (file: File, region: string) => {
    predictAbortRef.current?.abort();
    const controller = new AbortController();
    predictAbortRef.current = controller;

    const currentRequestId = ++requestIdRef.current;

    setIsLoading(true);
    setError(null);
    setResult(null);

    try {
      const prediction = await predictWaste(file, region, controller.signal);
      if (controller.signal.aborted || currentRequestId !== requestIdRef.current) {
        return;
      }
      setResult(prediction);
      setModelStatus('ready');
    } catch (err) {
      if (isAbortError(err) || currentRequestId !== requestIdRef.current) {
        return;
      }

      if (err instanceof WasteApiError) {
        if (err.kind === 'model_loading') {
          setModelStatus('loading');
        } else if (err.kind === 'network') {
          setModelStatus('offline');
        }
        setError({
          message: err.message,
          kind: err.kind,
          retryable: err.retryable,
        });
      } else {
        setError({
          message: 'An unexpected error occurred while analyzing your photo.',
          kind: 'server',
          retryable: true,
        });
      }
    } finally {
      if (!controller.signal.aborted && currentRequestId === requestIdRef.current) {
        setIsLoading(false);
      }
    }
  }, []);

  const handleFileSelect = useCallback(
    (file: File) => {
      const validation = validateImageFile(file);
      if (!validation.valid) {
        predictAbortRef.current?.abort();
        setSelectedFile(null);
        setResult(null);
        setIsLoading(false);
        setError({
          message: validation.error,
          kind: 'validation',
          retryable: false,
        });
        return;
      }

      setSelectedFile(file);
      void runPrediction(file, selectedRegion);
    },
    [runPrediction, selectedRegion],
  );

  const handleRegionChange = useCallback(
    (newRegion: string) => {
      setSelectedRegion(newRegion);
      if (selectedFile) {
        void runPrediction(selectedFile, newRegion);
      }
    },
    [runPrediction, selectedFile],
  );

  const handleRetry = useCallback(() => {
    if (selectedFile) {
      void runPrediction(selectedFile, selectedRegion);
    }
  }, [runPrediction, selectedFile, selectedRegion]);

  const handleReset = useCallback(() => {
    predictAbortRef.current?.abort();
    requestIdRef.current += 1;
    setSelectedFile(null);
    setResult(null);
    setError(null);
    setIsLoading(false);
  }, []);

  const handleLiveCameraCapture = useCallback(
    (file: File) => {
      setIsCameraOpen(false);
      handleFileSelect(file);
    },
    [handleFileSelect],
  );

  return (
    <div className="flex min-h-screen flex-col bg-slate-50 text-slate-900">
      <Header
        regions={regions}
        selectedRegion={selectedRegion}
        onRegionChange={handleRegionChange}
        disabled={isLoading}
        modelStatus={modelStatus}
      />

      <main className="mx-auto w-full max-w-2xl flex-1 space-y-5 px-4 py-6 sm:py-8">
        {error && (
          <ErrorBanner
            message={error.message}
            kind={error.kind}
            canRetry={error.retryable && Boolean(selectedFile)}
            onRetry={handleRetry}
            onReset={handleReset}
          />
        )}

        {!selectedFile ? (
          <UploadZone
            onFileSelect={handleFileSelect}
            onOpenLiveCamera={() => setIsCameraOpen(true)}
            supportsLiveCamera={supportsLiveCamera}
            disabled={isLoading}
          />
        ) : (
          <div className="space-y-5">
            {previewUrl && (
              <ImagePreviewCard
                previewUrl={previewUrl}
                fileName={selectedFile.name}
                fileSize={selectedFile.size}
                isLoading={isLoading}
                onRetake={handleReset}
              />
            )}

            {isLoading && <LoadingSkeleton />}

            {!isLoading && result && (
              <ResultCard result={result} onRetake={handleReset} />
            )}
          </div>
        )}
      </main>

      <Footer />

      <CameraModal
        isOpen={isCameraOpen}
        onClose={() => setIsCameraOpen(false)}
        onCapture={handleLiveCameraCapture}
      />
    </div>
  );
}

export default App;
