# Waste Segregation AI

**Instant camera/photo waste sorting with region-aware bin colors, safe disposal steps, and zero-retention privacy.**

Waste Segregation AI lets users snap or upload a photo of a household item and immediately see which bin it belongs in, how to prepare it (rinse, flatten, tape battery terminals), and any hazardous-waste warnings. Images are validated and stripped of EXIF/GPS metadata strictly in RAM with zero disk retention, and disposal instructions are served deterministically from a structured YAML knowledge base—eliminating runtime LLM hallucinations.

---

## Screenshots

![Waste Segregation AI home screen with camera capture, drag-and-drop upload, and region selector](docs/screenshots/home.png)

---

## Architecture

```mermaid
flowchart LR
    Browser["Browser (React + Tailwind)"]
    Proxy["Nginx / Vite Proxy (/api/*)"]
    API["FastAPI (/predict, /health, /regions, /categories)"]
    Preprocess["ml.preprocess (EXIF/GPS strip in RAM)"]
    Classifier["Pluggable Classifier (hybrid: SigLIP2 + CLIP zero-shot)"]
    Guidance["DisposalGuidanceStore (knowledge/disposal_guidance.yaml)"]
    Result["Result Card"]

    Browser -->|"Multipart image + region"| Proxy
    Proxy -->|"Strips /api prefix"| API
    API --> Preprocess
    Preprocess -->|"Sanitized RGB image"| Classifier
    Classifier -->|"Canonical category + scores"| Guidance
    Guidance -->|"Localized bin & safety steps"| Result
```

For deeper architectural details and container topology, see [docs/architecture.md](docs/architecture.md).

---

## 5-Command Quick Start (Docker Compose)

```bash
git clone <your-repo-url> waste-segregation-ai
cd waste-segregation-ai
cp .env.example .env
docker compose up --build -d
# Open http://localhost:3000 (API docs at http://localhost:8000/docs)
```

> **Local Dev (without Docker):** Run the backend with `uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000` (inside your Python 3.12 virtual environment) and the frontend with `cd frontend && npm install && npm run dev` (serves at `http://localhost:5173`).

---

## Tech Stack

- **Backend & ML:** FastAPI, PyTorch (CPU), Hugging Face Transformers, Pillow, PyYAML, Pydantic v2
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Lucide Icons
- **DevOps & CI:** Docker Compose, Nginx (`1.27-alpine`), GitHub Actions (`ruff`, `pytest`, `vitest`, `tsc` + `vite build`)

---

## Model Credits, Licenses & Sanity-Test Results

All models are downloaded at runtime into the Hugging Face cache (never committed to Git). Sanity tests were run on **11 synthetic waste and non-waste sample images** across all three pluggable backends configured in [`ml/config.yaml`](ml/config.yaml):

| Backend (`ML_BACKEND`) | Model(s) | License | 11-Sample Sanity Accuracy | Mean Latency | Notes |
| --- | --- | --- | --- | --- | --- |
| `hf_waste` | [`prithivMLmods/Augmented-Waste-Classifier-SigLIP2`](https://huggingface.co/prithivMLmods/Augmented-Waste-Classifier-SigLIP2) (fine-tuned from `google/siglip2-base-patch16-224`, 10 classes) | `Apache-2.0` | **7/11 (63.6%)** | **282.43 ms** | Cannot classify `e-waste`, `hazardous`, `medical`, or non-waste `unsure` directly |
| `clip_zeroshot` | [`openai/clip-vit-base-patch32`](https://huggingface.co/openai/clip-vit-base-patch32) | `MIT` (OpenAI CLIP) | **11/11 (100.0%)** | **116.92 ms** | Zero-shot across all 13 canonical categories + non-waste `unsure` |
| `hybrid` *(default)* | SigLIP2 (`0.35` weight) + CLIP zero-shot (`0.65` weight) + specialized/unsure overrides | `Apache-2.0` + `MIT` | **11/11 (100.0%)** | **373.08 ms** | Combines domain-tuned waste features with broad zero-shot hazard & non-waste coverage |

**Observed Live Browser Upload Test (`plastic_bottle.png`):**
- **Predicted Category:** `Plastic` (`75%` confidence)
- **Mapped Bin:** `Blue` — `Dry / Recyclable Waste (Blue Bin)`
- **End-to-End Latency:** `404 ms`

For full configuration and rationale, see [docs/model_evaluation.md](docs/model_evaluation.md).

---

## Assumptions & Limitations

### Assumptions
- **Default Region:** Configured for **India** (`DEFAULT_REGION=india`, aligned with Solid Waste Management Rules 2016), with swappable `eu` and `us` guidance profiles in [`knowledge/disposal_guidance.yaml`](knowledge/disposal_guidance.yaml).
- **No Training / Fine-Tuning:** Uses pre-trained open-source vision models (`Apache-2.0` / `MIT`) out of the box without custom dataset training.
- **Deterministic Guidance:** Disposal rules, bin colors, and safety warnings come from structured YAML rather than a generative LLM.
- **Upload & Compute Limits:** Default max image size is `10 MB` (`MAX_IMAGE_BYTES=10485760`), running CPU inference via PyTorch.

### Limitations
- **Synthetic Sanity Check ≠ Field Benchmark:** The 11-sample sanity test validates pipeline wiring and class coverage on synthetic sample images; it is not a large-scale real-world field accuracy benchmark.
- **Scene Complexity:** Cluttered multi-item photos, heavy occlusion, or poor lighting may reduce confidence below the `0.55` threshold and trigger `"Unsure, please retake the photo"`.
- **Municipal Variations:** Local bin colors and collection rules vary by city or ward; users should verify specialized/hazardous drop-off rules with their local municipality.
- **Docker Verification:** A Docker daemon was not available on the build host, so `backend/Dockerfile`, `frontend/Dockerfile`, and `docker-compose.yml` were validated structurally rather than executed live with `docker compose up`.

---

## License

Released under the [MIT License](LICENSE).
