export type ConfidenceTone = 'high' | 'medium' | 'low';

/**
 * Normalize confidence values returned either as 0..1 probabilities or 0..100 percentages
 * into an integer percentage clamped between 0 and 100.
 */
export function normalizeConfidencePercent(value: number): number {
  if (!Number.isFinite(value) || value <= 0) return 0;
  const pct = value <= 1 ? value * 100 : value;
  return Math.min(100, Math.max(0, Math.round(pct)));
}

/** Return semantic confidence level for color-coding and badges. */
export function getConfidenceTone(percent: number, isUnsure: boolean): ConfidenceTone {
  if (isUnsure || percent < 50) return 'low';
  if (percent < 75) return 'medium';
  return 'high';
}

/** Human-friendly confidence description. */
export function getConfidenceLabel(percent: number, isUnsure: boolean): string {
  const tone = getConfidenceTone(percent, isUnsure);
  if (tone === 'high') return 'High confidence';
  if (tone === 'medium') return 'Moderate confidence';
  return 'Low confidence';
}

/** Validate hex colors from the API before applying inline styles. */
export function getSafeHexColor(hex: string | null | undefined): string {
  if (!hex) return '#64748B';
  const trimmed = hex.trim();
  if (/^#([0-9A-Fa-f]{3}|[0-9A-Fa-f]{6})$/.test(trimmed)) {
    return trimmed;
  }
  return '#64748B';
}

/** Determine whether a hex color is visually light so foreground icons/borders maintain contrast. */
export function isLightHexColor(hex: string): boolean {
  const safe = getSafeHexColor(hex).slice(1);
  const fullHex =
    safe.length === 3
      ? safe
          .split('')
          .map((ch) => ch + ch)
          .join('')
      : safe;

  const r = parseInt(fullHex.slice(0, 2), 16);
  const g = parseInt(fullHex.slice(2, 4), 16);
  const b = parseInt(fullHex.slice(4, 6), 16);

  // Perceived brightness (YIQ formula)
  const brightness = (r * 299 + g * 587 + b * 114) / 1000;
  return brightness >= 180;
}

/** Format a category slug like `e_waste` into readable title text (`E Waste`). */
export function formatCategorySlug(slug: string): string {
  return slug
    .trim()
    .replace(/[_-]+/g, ' ')
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}
