export const MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024; // 10 MB

export const FILE_ACCEPT_ATTRIBUTE =
  'image/jpeg,image/png,image/webp,image/bmp,image/gif';

export const ALLOWED_IMAGE_MIME_TYPES = new Set([
  'image/jpeg',
  'image/jpg',
  'image/png',
  'image/webp',
  'image/bmp',
  'image/gif',
]);

const ALLOWED_IMAGE_EXTENSION_PATTERN = /\.(jpe?g|png|webp|bmp|gif)$/i;

export type FileValidationResult =
  | { valid: true }
  | { valid: false; error: string };

/** Format byte count into a concise human-readable label. */
export function formatFileSize(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) return '0 B';
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${Math.round(kb)} KB`;
  const mb = kb / 1024;
  return `${mb.toFixed(1)} MB`;
}

/**
 * Validate an image file client-side before sending it to the prediction API.
 * Enforces supported raster image types and the 10 MB size ceiling.
 */
export function validateImageFile(file: File | null | undefined): FileValidationResult {
  if (!file) {
    return { valid: false, error: 'Please select an image file to analyze.' };
  }

  if (file.size <= 0) {
    return {
      valid: false,
      error: 'The selected image file appears to be empty. Please choose another photo.',
    };
  }

  const normalizedMime = file.type.trim().toLowerCase();
  const hasAllowedMime = normalizedMime !== '' && ALLOWED_IMAGE_MIME_TYPES.has(normalizedMime);
  const hasAllowedExtension = ALLOWED_IMAGE_EXTENSION_PATTERN.test(file.name || '');

  // Some mobile browsers omit file.type on camera captures; fall back to extension only when MIME is blank.
  const isSupportedType =
    hasAllowedMime || (normalizedMime === '' && hasAllowedExtension);

  if (!isSupportedType) {
    return {
      valid: false,
      error:
        'Unsupported file format. Please upload a JPEG, PNG, WebP, BMP, or GIF photo.',
    };
  }

  if (file.size > MAX_FILE_SIZE_BYTES) {
    return {
      valid: false,
      error: `Image is too large (${formatFileSize(file.size)}). Maximum allowed size is 10 MB.`,
    };
  }

  return { valid: true };
}
