import type {
  ApiErrorKind,
  HealthResponse,
  PredictResponse,
  RegionsResponse,
} from '../types/waste';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/+$/, '');

export class WasteApiError extends Error {
  readonly kind: ApiErrorKind;
  readonly status?: number;
  readonly retryable: boolean;

  constructor(
    message: string,
    kind: ApiErrorKind,
    status?: number,
    retryable = true,
  ) {
    super(message);
    this.name = 'WasteApiError';
    this.kind = kind;
    this.status = status;
    this.retryable = retryable;
  }
}

export function isAbortError(error: unknown): boolean {
  return (
    (error instanceof DOMException && error.name === 'AbortError') ||
    (error instanceof Error && error.name === 'AbortError')
  );
}

async function extractErrorDetail(response: Response): Promise<string | null> {
  try {
    const contentType = response.headers.get('content-type') || '';
    if (!contentType.includes('application/json')) return null;
    const data = (await response.json()) as {
      detail?: string | Array<{ msg?: string }>;
      message?: string;
    };

    if (typeof data.detail === 'string' && data.detail.trim()) {
      return data.detail.trim();
    }
    if (Array.isArray(data.detail) && data.detail.length > 0) {
      const firstMsg = data.detail[0]?.msg;
      if (typeof firstMsg === 'string' && firstMsg.trim()) {
        return firstMsg.trim();
      }
    }
    if (typeof data.message === 'string' && data.message.trim()) {
      return data.message.trim();
    }
    return null;
  } catch {
    return null;
  }
}

async function mapHttpError(response: Response): Promise<WasteApiError> {
  const detail = await extractErrorDetail(response);
  const { status } = response;

  if (status === 413) {
    return new WasteApiError(
      detail || 'Uploaded photo exceeds the 10 MB limit. Please compress or pick a smaller image.',
      'payload_too_large',
      status,
      false,
    );
  }

  if (status === 415) {
    return new WasteApiError(
      detail || 'Unsupported image format. Please use JPEG, PNG, WebP, BMP, or GIF.',
      'unsupported_media',
      status,
      false,
    );
  }

  if (status === 400 || status === 422) {
    return new WasteApiError(
      detail || 'The image could not be processed. Please try a clearer JPEG or PNG photo.',
      'bad_request',
      status,
      false,
    );
  }

  if (status === 503) {
    return new WasteApiError(
      detail || 'The AI model is still loading. Wait a few seconds and retry.',
      'model_loading',
      status,
      true,
    );
  }

  return new WasteApiError(
    detail || `Server error (${status}). Please try again shortly.`,
    'server',
    status,
    true,
  );
}

export async function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  try {
    const response = await fetch(`${API_BASE}/health`, {
      method: 'GET',
      signal,
    });
    if (!response.ok) {
      throw await mapHttpError(response);
    }
    return (await response.json()) as HealthResponse;
  } catch (error) {
    if (isAbortError(error) || error instanceof WasteApiError) throw error;
    throw new WasteApiError(
      'Unable to reach the backend health endpoint.',
      'network',
      undefined,
      true,
    );
  }
}

export async function fetchRegions(signal?: AbortSignal): Promise<RegionsResponse> {
  try {
    const response = await fetch(`${API_BASE}/regions`, {
      method: 'GET',
      signal,
    });
    if (!response.ok) {
      throw await mapHttpError(response);
    }
    return (await response.json()) as RegionsResponse;
  } catch (error) {
    if (isAbortError(error) || error instanceof WasteApiError) throw error;
    throw new WasteApiError(
      'Unable to load regional rules from the server.',
      'network',
      undefined,
      true,
    );
  }
}

export async function predictWaste(
  file: File,
  region: string,
  signal?: AbortSignal,
): Promise<PredictResponse> {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('region', region);

  try {
    const response = await fetch(`${API_BASE}/predict`, {
      method: 'POST',
      body: formData,
      signal,
    });

    if (!response.ok) {
      throw await mapHttpError(response);
    }

    return (await response.json()) as PredictResponse;
  } catch (error) {
    if (isAbortError(error) || error instanceof WasteApiError) throw error;
    throw new WasteApiError(
      'Unable to connect to the classification server. Please check your network and try again.',
      'network',
      undefined,
      true,
    );
  }
}
