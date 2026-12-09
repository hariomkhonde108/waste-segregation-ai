import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { ConfidenceBar } from '../components/ConfidenceBar';

describe('ConfidenceBar', () => {
  it('renders normalized percentage and accessible progressbar for high confidence', () => {
    render(<ConfidenceBar confidence={0.89} isUnsure={false} />);

    expect(screen.getByText('89%')).toBeInTheDocument();
    expect(screen.getByText('High confidence')).toBeInTheDocument();

    const bar = screen.getByRole('progressbar', { name: /confidence/i });
    expect(bar).toHaveAttribute('aria-valuenow', '89');
    expect(bar).toHaveAttribute('data-tone', 'high');
  });

  it('marks moderate confidence between 50% and 74%', () => {
    render(<ConfidenceBar confidence={0.62} isUnsure={false} />);

    expect(screen.getByText('62%')).toBeInTheDocument();
    expect(screen.getByText('Moderate confidence')).toBeInTheDocument();
    expect(screen.getByRole('progressbar')).toHaveAttribute('data-tone', 'medium');
  });

  it('forces low confidence tone when isUnsure is true', () => {
    render(<ConfidenceBar confidence={0.55} isUnsure={true} />);

    expect(screen.getByText('55%')).toBeInTheDocument();
    expect(screen.getByText('Low confidence')).toBeInTheDocument();
    expect(screen.getByRole('progressbar')).toHaveAttribute('data-tone', 'low');
  });
});
