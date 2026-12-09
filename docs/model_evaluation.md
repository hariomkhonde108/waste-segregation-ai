# Model Selection & Sanity Evaluation Report

## 1. Model Selection Rationale

Waste Segregation AI requires coverage across **13 canonical categories** (`plastic`, `paper`, `cardboard`, `glass`, `metal`, `organic`, `textile`, `e-waste`, `battery`, `hazardous`, `medical`, `other`, `unsure`) with fast CPU inference and permissive open-source licensing.

- **`hf_waste` (`prithivMLmods/Augmented-Waste-Classifier-SigLIP2`)**:
  - Fine-tuned from `google/siglip2-base-patch16-224` on 10 waste classes (`Battery`, `Biological`, `Cardboard`, `Clothes`, `Glass`, `Metal`, `Paper`, `Plastic`, `Shoes`, `Trash`).
  - Strong on common household recyclables and organics, but lacks native classes for `e-waste`, `hazardous`, `medical`, and non-waste rejection (`unsure`).
- **`clip_zeroshot` (`openai/clip-vit-base-patch32`)**:
  - Evaluates curated text prompts across all 13 canonical categories, including `e-waste`, `hazardous`, `medical`, and non-waste scenes (`unsure`).
  - Fast CPU inference and strong zero-shot separation on distinct visual concepts.
- **`hybrid` (Default)**:
  - Blends `hf_waste` (`0.35` weight) and `clip_zeroshot` (`0.65` weight) while allowing `clip_zeroshot` to override when `unsure` exceeds `0.55` or when specialized safety-critical categories (`e-waste`, `hazardous`, `medical`) exceed `0.45`.

---

## 2. License Verification

| Model ID | Upstream / Base | Verified License |
| --- | --- | --- |
| `prithivMLmods/Augmented-Waste-Classifier-SigLIP2` | `google/siglip2-base-patch16-224` | `Apache-2.0` |
| `openai/clip-vit-base-patch32` | OpenAI CLIP | `MIT` |

---

## 3. Pluggable Classifier Configuration (`ml/config.yaml`)

The active backend and ensemble thresholds are controlled declaratively in [`ml/config.yaml`](../ml/config.yaml) and can be overridden at runtime via the `ML_BACKEND` environment variable (`hybrid`, `clip_zeroshot`, or `hf_waste`):

- `active_backend: "hybrid"`
- `confidence_threshold: 0.55` (below this, predictions are flagged `is_unsure: true`)
- `top_k: 3`
- `hazardous_categories: ["battery", "e-waste", "hazardous", "medical"]` (`hazardous_min_confidence: 0.01`)
- `hybrid.hf_weight: 0.35`, `hybrid.clip_weight: 0.65`
- `hybrid.unsure_override_threshold: 0.55`
- `hybrid.specialized_override_threshold: 0.45`

---

## 4. 11-Sample Sanity-Test Results

All three backends were evaluated on **11 synthetic waste and non-waste sample images** on CPU:

| Backend | Model(s) | License | Correct / Total | Accuracy | Mean Latency | Observed Behavior |
| --- | --- | --- | --- | --- | --- | --- |
| `hf_waste` | `prithivMLmods/Augmented-Waste-Classifier-SigLIP2` | `Apache-2.0` | **7 / 11** | **63.6%** | **282.43 ms** | Cannot classify `e-waste`, `hazardous`, `medical`, or non-waste `unsure` directly |
| `clip_zeroshot` | `openai/clip-vit-base-patch32` | `MIT` | **11 / 11** | **100.0%** | **116.92 ms** | Classifies all 13 canonical categories + non-waste `unsure` |
| `hybrid` *(default)* | SigLIP2 + CLIP zero-shot | `Apache-2.0` + `MIT` | **11 / 11** | **100.0%** | **373.08 ms** | Full 13-category coverage combining fine-tuned waste priors with CLIP overrides |

### Live End-to-End Browser Upload Verification
- **Sample:** `plastic_bottle.png`
- **Predicted Category:** `Plastic` (`75%` confidence)
- **Disposal Guidance:** `Blue` (`Dry / Recyclable Waste (Blue Bin)`)
- **End-to-End Latency:** `404 ms`

> **Note:** These sanity results verify end-to-end model loading, preprocessing, and class-mapping correctness on synthetic samples. They should not be interpreted as a real-world field accuracy benchmark.
