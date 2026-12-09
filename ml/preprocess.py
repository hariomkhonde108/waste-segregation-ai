"""In-memory image validation and EXIF/metadata stripping via Pillow."""

from __future__ import annotations

import io

from PIL import Image, ImageOps, UnidentifiedImageError

ALLOWED_IMAGE_FORMATS: frozenset[str] = frozenset({"JPEG", "PNG", "WEBP", "BMP", "GIF"})
ALLOWED_MIME_TYPES: frozenset[str] = frozenset(
    {
        "image/jpeg",
        "image/jpg",
        "image/png",
        "image/webp",
        "image/bmp",
        "image/gif",
    }
)


class ImageValidationError(ValueError):
    """Validation error carrying an HTTP-friendly status code (400, 413, or 415)."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _validate_content_type(content_type: str | None) -> None:
    if content_type is None:
        return
    mime = content_type.split(";", 1)[0].strip().lower()
    if not mime or mime == "application/octet-stream":
        return
    if mime not in ALLOWED_MIME_TYPES:
        raise ImageValidationError(
            f"Unsupported media type {mime!r}. Expected JPEG, PNG, WEBP, BMP, or GIF.",
            status_code=415,
        )


def _to_opaque_rgb(image: Image.Image) -> Image.Image:
    # Composite alpha-bearing images over white so transparent PNGs don't turn black.
    has_transparency = image.mode in ("RGBA", "LA") or (
        image.mode == "P" and "transparency" in image.info
    )
    if has_transparency:
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, (255, 255, 255))
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    if image.mode == "RGB":
        return image
    return image.convert("RGB")


def strip_exif_and_validate(
    raw_bytes: bytes,
    content_type: str | None = None,
    max_bytes: int = 10 * 1024 * 1024,
) -> Image.Image:
    """Validate uploaded image bytes in RAM and return a metadata-free RGB PIL Image."""
    if max_bytes <= 0:
        raise ValueError("max_bytes must be a positive integer.")

    if not isinstance(raw_bytes, (bytes, bytearray)) or len(raw_bytes) == 0:
        raise ImageValidationError("Uploaded image payload is empty.", status_code=400)

    if len(raw_bytes) > max_bytes:
        raise ImageValidationError(
            f"Image exceeds maximum allowed size of {max_bytes} bytes.",
            status_code=413,
        )

    _validate_content_type(content_type)

    raw_buffer = bytes(raw_bytes)

    try:
        with Image.open(io.BytesIO(raw_buffer)) as probe:
            detected_format = (probe.format or "").upper()
            if detected_format and detected_format not in ALLOWED_IMAGE_FORMATS:
                raise ImageValidationError(
                    f"Unsupported image format: {detected_format}.",
                    status_code=415,
                )
            probe.verify()
    except ImageValidationError:
        raise
    except Image.DecompressionBombError as exc:
        raise ImageValidationError(
            "Image dimensions exceed safe decoding limits.",
            status_code=413,
        ) from exc
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, EOFError) as exc:
        raise ImageValidationError(
            "Invalid or corrupted image payload.",
            status_code=400,
        ) from exc

    if detected_format not in ALLOWED_IMAGE_FORMATS:
        raise ImageValidationError(
            f"Unsupported image format: {detected_format or 'unknown'}.",
            status_code=415,
        )

    try:
        with Image.open(io.BytesIO(raw_buffer)) as img:
            reopened_format = (img.format or "").upper()
            if reopened_format not in ALLOWED_IMAGE_FORMATS:
                raise ImageValidationError(
                    f"Unsupported image format: {reopened_format or 'unknown'}.",
                    status_code=415,
                )
            # Apply EXIF orientation before stripping metadata so rotated photos stay upright.
            transposed = ImageOps.exif_transpose(img)
            rgb = _to_opaque_rgb(transposed)
            # Recreate solely from raw pixel bytes to guarantee zero EXIF/GPS/XMP/ICC info.
            return Image.frombytes("RGB", rgb.size, rgb.tobytes())
    except ImageValidationError:
        raise
    except Image.DecompressionBombError as exc:
        raise ImageValidationError(
            "Image dimensions exceed safe decoding limits.",
            status_code=413,
        ) from exc
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, EOFError) as exc:
        raise ImageValidationError(
            "Failed to decode image pixels safely.",
            status_code=400,
        ) from exc
