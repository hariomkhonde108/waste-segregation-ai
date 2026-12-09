import { describe, expect, it } from 'vitest';
import {
  formatFileSize,
  MAX_FILE_SIZE_BYTES,
  validateImageFile,
} from '../utils/validation';
import {
  getSafeHexColor,
  isLightHexColor,
  normalizeConfidencePercent,
} from '../utils/formatting';

function makeFile(name: string, type: string, sizeBytes: number): File {
  const file = new File(['x'], name, { type });
  Object.defineProperty(file, 'size', { value: sizeBytes, configurable: true });
  return file;
}

describe('validateImageFile', () => {
  it('accepts valid JPEG, PNG, WebP, BMP, and GIF images under 10 MB', () => {
    const validFiles = [
      makeFile('bottle.jpg', 'image/jpeg', 500_000),
      makeFile('can.png', 'image/png', 1_200_000),
      makeFile('box.webp', 'image/webp', 250_000),
      makeFile('leaf.bmp', 'image/bmp', 100_000),
      makeFile('battery.gif', 'image/gif', 80_000),
    ];

    for (const file of validFiles) {
      expect(validateImageFile(file)).toEqual({ valid: true });
    }
  });

  it('accepts camera files with empty MIME type if extension is valid', () => {
    const cameraFile = makeFile('IMG_20261209.JPG', '', 2_000_000);
    expect(validateImageFile(cameraFile)).toEqual({ valid: true });
  });

  it('rejects empty 0-byte files', () => {
    const emptyFile = makeFile('empty.jpg', 'image/jpeg', 0);
    const result = validateImageFile(emptyFile);
    expect(result.valid).toBe(false);
    if (!result.valid) {
      expect(result.error).toMatch(/empty/i);
    }
  });

  it('rejects unsupported file formats such as PDF or SVG', () => {
    const pdf = makeFile('document.pdf', 'application/pdf', 20_000);
    const svg = makeFile('vector.svg', 'image/svg+xml', 15_000);

    const pdfRes = validateImageFile(pdf);
    const svgRes = validateImageFile(svg);

    expect(pdfRes.valid).toBe(false);
    expect(svgRes.valid).toBe(false);
    if (!pdfRes.valid) {
      expect(pdfRes.error).toMatch(/unsupported file format/i);
    }
  });

  it('rejects files larger than 10 MB', () => {
    const oversized = makeFile('huge.jpg', 'image/jpeg', MAX_FILE_SIZE_BYTES + 1);
    const result = validateImageFile(oversized);
    expect(result.valid).toBe(false);
    if (!result.valid) {
      expect(result.error).toMatch(/too large/i);
      expect(result.error).toMatch(/10 MB/i);
    }
  });
});

describe('formatting utilities', () => {
  it('formats file sizes cleanly', () => {
    expect(formatFileSize(512)).toBe('512 B');
    expect(formatFileSize(2048)).toBe('2 KB');
    expect(formatFileSize(5 * 1024 * 1024)).toBe('5.0 MB');
  });

  it('normalizes 0..1 and 0..100 confidence values', () => {
    expect(normalizeConfidencePercent(0.874)).toBe(87);
    expect(normalizeConfidencePercent(1)).toBe(100);
    expect(normalizeConfidencePercent(64.6)).toBe(65);
    expect(normalizeConfidencePercent(-0.2)).toBe(0);
    expect(normalizeConfidencePercent(120)).toBe(100);
  });

  it('validates hex colors and detects light swatches', () => {
    expect(getSafeHexColor('#16A34A')).toBe('#16A34A');
    expect(getSafeHexColor('javascript:alert(1)')).toBe('#64748B');
    expect(isLightHexColor('#FFFFFF')).toBe(true);
    expect(isLightHexColor('#FACC15')).toBe(true);
    expect(isLightHexColor('#16A34A')).toBe(false);
  });
});
