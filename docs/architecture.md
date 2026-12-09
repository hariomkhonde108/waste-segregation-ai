# Architecture Overview

Waste Segregation AI is a privacy-first web application that classifies waste item photos into canonical disposal categories and maps predictions to localized, region-aware bin rules and safety instructions.

## System Architecture

```mermaid
flowchart LR
    Browser["Browser (React + TypeScript SPA)"]
    Proxy["Nginx / Vite Reverse Proxy (/api/*)"]
    API["FastAPI Backend (/predict, /health, /categories, /regions)"]
    Preprocess["ml.preprocess (In-memory validation, EXIF/GPS strip, RGB normalize)"]
    Classifier["Pluggable Classifier (hf_waste | clip_zeroshot | hybrid)"]
    Guidance["DisposalGuidanceStore (knowledge/disposal_guidance.yaml)"]
    Response["JSON PredictResponse (bin, instructions, hazard warning, privacy flag)"]

    Browser -->|"Multipart image + region"| Proxy
    Proxy -->|"Strips /api prefix"| API
    API --> Preprocess
    Preprocess -->|"Sanitized PIL.Image"| Classifier
    Classifier -->|"Canonical category + scores"| Guidance
    Guidance -->|"Region-specific bin & steps"| Response
    Response --> Browser
```

## Request Lifecycle (`POST /predict`)

1. **Client Upload**: The React SPA sends a `multipart/form-data` request with `file` and optional `region` (defaulting to `india` via `DEFAULT_REGION`) to `/api/predict`.
2. **Reverse Proxy**:
   - In local development, Vite proxies `/api/*` to `http://127.0.0.1:8000/*`.
   - In Docker production, Nginx (`frontend/nginx.conf`) serves the static SPA bundle and proxies `/api/*` to `http://backend:8000/*` with `client_max_body_size 12m`.
3. **In-Memory Validation & Privacy Strip (`ml.preprocess`)**:
   - Validates image size (`MAX_IMAGE_BYTES`, default 10 MiB) and image format (`PIL.Image`).
   - Strips EXIF, GPS, and embedded metadata in memory without writing uploaded images to disk.
4. **Pluggable ML Inference (`ml/`)**:
   - Selected via `ML_BACKEND` (`hybrid`, `clip_zeroshot`, or `hf_waste`).
   - Returns a `ClassificationResult` with the top canonical waste category, confidence score, top-k predictions, uncertainty flag, and model metadata.
5. **Localized Disposal Guidance (`backend/guidance.py` + `knowledge/disposal_guidance.yaml`)**:
   - Resolves the predicted canonical category and requested region to a bin color/name, preparation steps, hazardous-waste warnings, and local disposal tips.
6. **Structured Response & Non-PII Logging**:
   - Returns a typed `PredictResponse` JSON payload with `privacy.exif_stripped: true` and `privacy.stored_on_server: false`.
   - Emits structured JSON logs containing operational metrics only (no image bytes, filenames, or user identifiers).

## Container Topology (`docker-compose.yml`)

- **`backend`**: Built from `backend/Dockerfile` (`python:3.12-slim` + CPU PyTorch), exposes port `8000`, persists Hugging Face model weights in the named `hf_cache` volume (`/root/.cache/huggingface`), and exposes `/health` for Docker healthchecks.
- **`frontend`**: Multi-stage build (`node:22-alpine` -> `nginx:1.27-alpine`), exposes port `3000` (mapped to container port `80`), and waits for `backend` to become `service_healthy` before starting.
