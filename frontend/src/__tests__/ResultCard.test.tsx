import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { ResultCard } from '../components/ResultCard';
import type { PredictResponse } from '../types/waste';

const BASE_RESULT: PredictResponse = {
  category: 'plastic',
  category_label: 'Plastic Bottle',
  confidence: 0.91,
  is_unsure: false,
  message: 'Plastic bottle detected with high confidence.',
  bin: {
    name: 'Dry Waste / Recyclables Bin',
    color: 'Blue',
    hex: '#2563EB',
  },
  steps: [
    'Empty any remaining liquid completely.',
    'Rinse briefly and crush to save bin space.',
    'Place in the Blue Dry Waste bin with cap secured.',
  ],
  warning: null,
  hazardous_warning: false,
  hazardous_caution_message: null,
  hazardous_categories_in_top3: [],
  top_predictions: [
    { category: 'plastic', category_label: 'Plastic Bottle', confidence: 0.91, is_hazardous: false },
    { category: 'glass', category_label: 'Glass Bottle', confidence: 0.06, is_hazardous: false },
    { category: 'metal', category_label: 'Metal Can', confidence: 0.03, is_hazardous: false },
  ],
  region: 'india',
  region_name: 'India (Swachh Bharat)',
  model: {
    backend: 'onnx',
    model_id: 'waste-vit-v1',
    inference_ms: 42.3,
  },
  privacy: {
    exif_stripped: true,
    image_stored: false,
  },
};

describe('ResultCard', () => {
  it('renders category, confidence bar, bin swatch, disposal steps, and top-3 predictions', async () => {
    const user = userEvent.setup();
    const onRetake = vi.fn();
    render(<ResultCard result={BASE_RESULT} onRetake={onRetake} />);

    expect(screen.getByRole('heading', { name: 'Plastic Bottle' })).toBeInTheDocument();
    expect(screen.getAllByText('Plastic Bottle').length).toBeGreaterThanOrEqual(2);
    expect(screen.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '91');
    expect(screen.getAllByText('91%').length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText('Dry Waste / Recyclables Bin')).toBeInTheDocument();
    expect(screen.getByText('Blue')).toBeInTheDocument();
    expect(screen.getByTestId('bin-color-swatch')).toHaveStyle({
      backgroundColor: '#2563EB',
    });

    expect(screen.getByText(/empty any remaining liquid/i)).toBeInTheDocument();
    expect(screen.getByText('Glass Bottle')).toBeInTheDocument();
    expect(screen.getByText('Metal Can')).toBeInTheDocument();
    expect(screen.queryByTestId('unsure-banner')).not.toBeInTheDocument();
    expect(screen.queryByTestId('hazardous-banner')).not.toBeInTheDocument();

    // Collapse top-3 list
    const toggleBtn = screen.getByRole('button', { name: /top 3 predictions/i });
    expect(toggleBtn).toHaveAttribute('aria-expanded', 'true');
    await user.click(toggleBtn);
    expect(toggleBtn).toHaveAttribute('aria-expanded', 'false');
    expect(screen.queryByText('Glass Bottle')).not.toBeInTheDocument();

    // Primary retake CTA
    await user.click(screen.getByRole('button', { name: /scan another item \/ retake/i }));
    expect(onRetake).toHaveBeenCalledTimes(1);
  });

  it('displays explicit unsure retake guidance when confidence is low', async () => {
    const user = userEvent.setup();
    const onRetake = vi.fn();
    const unsureResult: PredictResponse = {
      ...BASE_RESULT,
      confidence: 0.34,
      is_unsure: true,
      message: 'Confidence is below threshold due to blur or cluttered background.',
    };

    render(<ResultCard result={unsureResult} onRetake={onRetake} />);

    const unsureBanner = screen.getByTestId('unsure-banner');
    expect(unsureBanner).toHaveTextContent(/unsure, please retake the photo/i);
    expect(unsureBanner).toHaveTextContent(/bright, even lighting/i);

    await user.click(screen.getByRole('button', { name: /retake \/ try another photo/i }));
    expect(onRetake).toHaveBeenCalledTimes(1);
  });

  it('shows hazardous caution banner when hazardous appears in top-3 predictions', () => {
    const resultWithTop3Hazard: PredictResponse = {
      ...BASE_RESULT,
      hazardous_warning: true,
      hazardous_caution_message: 'Check item label: hazardous chemical bottle appeared in top 3 matches.',
      hazardous_categories_in_top3: ['hazardous'],
      top_predictions: [
        { category: 'plastic', category_label: 'Plastic Bottle', confidence: 0.61, is_hazardous: false },
        { category: 'hazardous', category_label: 'Chemical Container', confidence: 0.28, is_hazardous: true },
        { category: 'metal', category_label: 'Metal Can', confidence: 0.11, is_hazardous: false },
      ],
    };

    render(<ResultCard result={resultWithTop3Hazard} onRetake={vi.fn()} />);

    expect(screen.getByTestId('hazardous-banner')).toBeInTheDocument();
    expect(screen.getByText(/chemical container/i)).toBeInTheDocument();
  });
});
