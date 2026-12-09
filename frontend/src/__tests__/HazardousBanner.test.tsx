import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { HazardousBanner } from '../components/HazardousBanner';

describe('HazardousBanner', () => {
  it('renders nothing when no hazardous signals are present', () => {
    const { container } = render(
      <HazardousBanner
        hazardousWarning={false}
        cautionMessage={null}
        warning={null}
        hazardousCategoriesInTop3={[]}
        predictedIsHazardous={false}
      />,
    );

    expect(container).toBeEmptyDOMElement();
  });

  it('renders alert banner when hazardous appears in top 3 even if #1 is non-hazardous', () => {
    render(
      <HazardousBanner
        hazardousWarning={true}
        cautionMessage="A hazardous category appeared among top matches. Inspect carefully before binning."
        warning="Do not crush batteries or chemical containers."
        hazardousCategoriesInTop3={['e_waste', 'hazardous_battery']}
        predictedIsHazardous={false}
      />,
    );

    const banner = screen.getByRole('alert');
    expect(banner).toBeInTheDocument();
    expect(banner).toHaveTextContent(/possible hazardous item detected/i);
    expect(banner).toHaveTextContent(/hazardous category appeared among top matches/i);
    expect(banner).toHaveTextContent(/do not crush batteries/i);
    expect(banner).toHaveTextContent('E Waste');
    expect(banner).toHaveTextContent('Hazardous Battery');
  });

  it('renders specialized heading when predicted category is hazardous', () => {
    render(
      <HazardousBanner
        hazardousWarning={true}
        cautionMessage="Take lithium batteries to an authorized e-waste collection point."
        warning={null}
        hazardousCategoriesInTop3={['hazardous']}
        predictedIsHazardous={true}
      />,
    );

    expect(
      screen.getByText(/hazardous waste caution — special disposal required/i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/take lithium batteries to an authorized/i),
    ).toBeInTheDocument();
  });
});
