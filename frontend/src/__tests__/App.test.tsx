import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from '../App';
import type { PredictResponse } from '../types/waste';

const MOCK_PREDICT_RESPONSE: PredictResponse = {
  category: 'organic',
  category_label: 'Organic Food Waste',
  confidence: 0.94,
  is_unsure: false,
  message: 'Organic food scraps identified.',
  bin: {
    name: 'Wet Waste Bin',
    color: 'Green',
    hex: '#16A34A',
  },
  steps: [
    'Drain excess liquids before tossing.',
    'Place directly in the Green Wet Waste bin or home compost.',
  ],
  warning: null,
  hazardous_warning: false,
  hazardous_caution_message: null,
  hazardous_categories_in_top3: [],
  top_predictions: [
    { category: 'organic', category_label: 'Organic Food Waste', confidence: 0.94, is_hazardous: false },
    { category: 'paper', category_label: 'Paper Napkin', confidence: 0.04, is_hazardous: false },
    { category: 'plastic', category_label: 'Food Wrapper', confidence: 0.02, is_hazardous: false },
  ],
  region: 'india',
  region_name: 'India (Swachh Bharat)',
  model: {
    backend: 'onnx',
    model_id: 'waste-net',
    inference_ms: 35,
  },
  privacy: {
    exif_stripped: true,
    image_stored: false,
  },
};

function createJsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('App integration flow', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('defaults region to india even when offline and blocks invalid files before API upload', async () => {
    const user = userEvent.setup({ applyAccept: false });
    const fetchMock = vi.fn().mockRejectedValue(new TypeError('Network offline'));
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);

    const regionSelect = screen.getByLabelText(/disposal region scheme/i) as HTMLSelectElement;
    expect(regionSelect.value).toBe('india');

    const badFile = new File(['%PDF-1.4'], 'manual.pdf', { type: 'application/pdf' });
    const uploadInput = screen.getByTestId('upload-file-input');
    await user.upload(uploadInput, badFile);

    expect(await screen.findByRole('alert')).toHaveTextContent(/unsupported file format/i);

    // Ensure /api/predict was never called for invalid client-side file
    const predictCalls = fetchMock.mock.calls.filter(([url]) =>
      String(url).includes('/predict'),
    );
    expect(predictCalls).toHaveLength(0);
  });

  it('uploads photo, sends FormData with file and region, displays result, and resets cleanly', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn<typeof fetch>(async (input) => {
      const url = String(input);
      if (url.endsWith('/regions')) {
        return createJsonResponse({
          default_region: 'india',
          regions: [
            { id: 'india', name: 'India (Swachh Bharat)', description: 'Green wet, Blue dry' },
            { id: 'eu', name: 'European Union', description: 'EU color bins' },
          ],
        });
      }
      if (url.endsWith('/health')) {
        return createJsonResponse({
          status: 'ok',
          model_loaded: true,
          active_backend: 'onnx',
          model_id: 'waste-net',
          default_region: 'india',
          supported_regions: ['india', 'eu'],
        });
      }
      if (url.endsWith('/predict')) {
        return createJsonResponse(MOCK_PREDICT_RESPONSE);
      }
      return createJsonResponse({}, 404);
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);

    const validImage = new File(['fake-image-bytes'], 'banana-peel.jpg', {
      type: 'image/jpeg',
    });
    const uploadInput = screen.getByTestId('upload-file-input');
    await user.upload(uploadInput, validImage);

    expect(await screen.findByRole('heading', { name: 'Organic Food Waste' })).toBeInTheDocument();
    expect(screen.getAllByText('Organic Food Waste').length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText('Wet Waste Bin')).toBeInTheDocument();
    expect(screen.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '94');
    expect(screen.getAllByText('94%').length).toBeGreaterThanOrEqual(2);

    const predictCall = fetchMock.mock.calls.find(([url]) =>
      String(url).endsWith('/predict'),
    );
    expect(predictCall).toBeDefined();
    const requestInit = predictCall?.[1];
    expect(requestInit?.method).toBe('POST');
    expect(requestInit?.body).toBeInstanceOf(FormData);
    const formData = requestInit?.body as FormData;
    expect(formData.get('region')).toBe('india');
    expect(formData.get('file')).toBeInstanceOf(File);

    await user.click(screen.getByRole('button', { name: /scan another item \/ retake/i }));
    await waitFor(() => {
      expect(screen.getByText(/snap or upload a waste item/i)).toBeInTheDocument();
    });
  });

  it('shows retryable error banner on 503 model loading and succeeds on retry', async () => {
    const user = userEvent.setup();
    let predictAttempt = 0;

    const fetchMock = vi.fn<typeof fetch>(async (input) => {
      const url = String(input);
      if (url.endsWith('/regions')) {
        return createJsonResponse({ default_region: 'india', regions: [] });
      }
      if (url.endsWith('/health')) {
        return createJsonResponse({
          status: 'loading',
          model_loaded: false,
          active_backend: 'onnx',
          model_id: 'waste-net',
          default_region: 'india',
          supported_regions: ['india'],
        });
      }
      if (url.endsWith('/predict')) {
        predictAttempt += 1;
        if (predictAttempt === 1) {
          return createJsonResponse({ detail: 'Model is still loading' }, 503);
        }
        return createJsonResponse(MOCK_PREDICT_RESPONSE);
      }
      return createJsonResponse({}, 404);
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<App />);

    const validImage = new File(['fake-image-bytes'], 'peel.png', {
      type: 'image/png',
    });
    await user.upload(screen.getByTestId('upload-file-input'), validImage);

    expect(await screen.findByRole('alert')).toHaveTextContent(/model is still loading/i);

    await user.click(screen.getByRole('button', { name: /retry analysis/i }));
    expect(await screen.findByRole('heading', { name: 'Organic Food Waste' })).toBeInTheDocument();
  });
});
