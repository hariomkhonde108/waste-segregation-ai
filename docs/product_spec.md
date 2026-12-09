# Waste Segregation AI — Product & Knowledge Base Specification

**Version:** 1.0  
**Default Region:** `india` (Swachh Bharat / Solid Waste Management Rules, 2016)  
**Knowledge Source of Truth:** [`knowledge/disposal_guidance.yaml`](../knowledge/disposal_guidance.yaml)

---

## 1. Problem Statement

Incorrect household waste sorting causes three severe downstream failures:
1. **Recyclable contamination:** Wet food waste mixed into dry recyclables ruins paper, cardboard, and plastics, sending entire loads to landfills.
2. **Worker injury & municipal fires:** Loose broken glass, syringes/sharps, and crushed lithium-ion batteries injure waste collectors and cause fires inside compactors and Material Recovery Facilities (MRFs).
3. **Regional rule confusion:** Disposal rules and bin colors differ sharply across regions (e.g., India's Dry/Wet/Domestic Hazardous scheme vs. EU/Germany's Yellow/Blue/Brown/Altglas system vs. US single-stream curbside recycling).

**Why no runtime LLM for disposal advice:** Generative LLMs can hallucinate dangerous disposal instructions (such as advising users to put lithium batteries or CFL bulbs into regular recycling bins) and add latency, cost, and external data exposure. **Waste Segregation AI strictly prohibits runtime LLM generation for disposal guidance.** Every bin assignment, disposal step, and safety warning is deterministically resolved from the hand-written, version-controlled [`knowledge/disposal_guidance.yaml`](../knowledge/disposal_guidance.yaml) knowledge base.

---

## 2. Core Design Principles

- **Deterministic Guidance:** Vision inference returns calibrated class scores across the canonical taxonomy only; all disposal instructions come exclusively from YAML lookup.
- **Safety First:** Hazardous classes (`e-waste`, `battery`, `hazardous`, `medical`) always display mandatory safety warnings, and a Top-3 Hazardous Caution Rule warns users whenever a hazardous class is a plausible runner-up.
- **Conservative Uncertainty Handling:** Ambiguous or out-of-distribution images trigger the `"Unsure, please retake the photo"` gate rather than guessing a bin.
- **Privacy by Architecture:** EXIF/GPS metadata is stripped immediately, images are processed solely in volatile RAM, and zero photos are stored on disk or transmitted to external LLMs.

---

## 3. End-to-End User Flow

```mermaid
flowchart TD
    A["1. Select Region Profile (Default: India)"] --> B["2. Capture Webcam Frame or Upload Photo"]
    B --> C["3. Privacy Sanitization (Strip EXIF/GPS in RAM)"]
    C --> D["4. Vision Classifier (13-Class Probabilities)"]
    D --> E{"5. Top-1 Confidence >= Threshold and Clear Margin?"}
    E -- No --> F["Fallback: unsure ('Unsure, please retake the photo')"]
    E -- Yes --> G["Primary Category Selected"]
    F --> H{"6. Any Hazardous Class in Top-3 >= Caution Threshold?"}
    G --> H
    H -- Yes --> I["Attach Top-3 Hazardous Caution Banner"]
    H -- No --> J["No Runner-up Hazard Caution Needed"]
    I --> K["7. Deterministic YAML Lookup (Active Region + Category)"]
    J --> K
    K --> L["8. Render Bin Badge, Hex Color, 2-4 Steps, Warnings & Top-3 Scores"]
    L --> M["9. User May Swap Region (Instant Re-map) or Retake Photo"]
```

### Flow Details
1. **Region Selection:** Defaults to `india`. Users can switch between `india`, `eu`, and `us` before or after classification; changing regions deterministically re-maps the same classification output using `disposal_guidance.yaml` without re-uploading the image.
2. **Photo Capture / Upload:** Accepts standard camera capture or image upload (`JPEG`, `PNG`, `WebP`) with a strict payload size cap (e.g., 10 MB).
3. **In-Memory Privacy Sanitization:** Image bytes are decoded into raw pixel array / re-encoded in memory, stripping all EXIF, GPS, IPTC, and XMP metadata before classification.
4. **Vision Classification:** Returns top-K predictions (`category`, `confidence`) over the 13 canonical keys.
5. **Policy & Safety Evaluation:** Applies the Low-Confidence Rule and Top-3 Hazardous Caution Rule.
6. **Deterministic Result Card:** Displays:
   - Category label and confidence score
   - Region-specific Bin Badge (`bin_name`, `bin_color`, `bin_hex`)
   - 2–4 short, actionable disposal steps
   - High-visibility safety warning banner (when `warning` is non-null or hazardous caution triggers)
   - Top-3 ranked candidate categories with probabilities

---

## 4. Canonical 13-Category Taxonomy

All model outputs, policy checks, and regional mappings MUST use these exact 13 canonical keys:

| # | Canonical Key | Display Label | `is_hazardous` | Scope & Examples | India Default Bin (`#Hex`) |
|---|---|---|---|---|---|
| 1 | `plastic` | Plastic | `false` | PET/HDPE bottles, tubs, jugs, rigid containers | Dry / Recyclable (`#2563EB` Blue) |
| 2 | `paper` | Paper | `false` | Clean office paper, newspapers, magazines, envelopes | Dry / Recyclable (`#2563EB` Blue) |
| 3 | `cardboard` | Cardboard | `false` | Corrugated shipping boxes, cereal/shoe cartons | Dry / Recyclable (`#2563EB` Blue) |
| 4 | `glass` | Glass | `false` | Food jars, beverage bottles (safety note for broken shards) | Dry / Recyclable (`#2563EB` Blue) |
| 5 | `metal` | Metal | `false` | Aluminum drink cans, tin food cans, clean foil/lids | Dry / Recyclable (`#2563EB` Blue) |
| 6 | `organic` | Organic / Food | `false` | Fruit/veg peels, food scraps, coffee grounds, yard waste | Wet / Biodegradable (`#16A34A` Green) |
| 7 | `textile` | Textile | `false` | Clothes, bedsheets, towels, shoes, clean fabric | Dry / Recyclable (`#2563EB` Blue) |
| 8 | `e-waste` | E-Waste | `true` | Phones, laptops, PCBs, chargers, cables, small electronics | E-Waste / Battery Drop-off (`#7C3AED` Purple) |
| 9 | `battery` | Battery | `true` | AA/AAA, Li-ion, button cells, laptop batteries, power banks | E-Waste / Battery Drop-off (`#7C3AED` Purple) |
| 10 | `hazardous` | Hazardous (Chemicals, Paint, Bulbs) | `true` | Paints, solvents, pesticides, CFL/tube lights, aerosols | Domestic Hazardous (`#DC2626` Red) |
| 11 | `medical` | Medical / Sharps | `true` | Syringes, needles, lancets, soiled bandages, sanitary/meds | Biomedical / Sanitary Bag (`#DC2626` Red) |
| 12 | `other` | Other | `false` | Non-hazardous ceramics, multi-layer wrappers, Styrofoam | Dry / Non-Recyclable (`#2563EB` Blue) |
| 13 | `unsure` | Unsure / Not Waste | `false` | Blurry, cluttered, non-waste, or low-confidence fallback | Retake Photo / Verify (`#64748B` Grey) |

---

## 5. Deterministic Safety & Decision Rules

### 5.1 Low-Confidence Rule ("Unsure, please retake the photo")
- **Trigger Conditions:**
  1. The classifier's `top_1` predicted category is `unsure`, **OR**
  2. `top_1.confidence < 0.55` (configurable `CONFIDENCE_THRESHOLD`), **OR**
  3. Top-1 vs. Top-2 margin `(top_1.confidence - top_2.confidence) < 0.10` when `top_1.confidence < 0.70` (ambiguous tie).
- **Behavior:**
  - Override the effective primary category to `unsure`.
  - Render the neutral Grey (`#64748B`) card with clear user prompt: **"Unsure, please retake the photo"**.
  - Show photography tips from `regions.<region>.categories.unsure.steps` (bright light, plain background, single item centered).
  - Never invent or force a Blue/Green/Red bin assignment when confidence is below threshold.

### 5.2 Top-3 Hazardous Caution Rule
- **Purpose:** Prevent a dangerous mis-sort when a hazardous item (e.g., an aluminum-cased power bank misclassified as `metal`, a blister pack misclassified as `plastic`, or a CFL bulb misclassified as `glass`) appears in the Top-3 predictions.
- **Trigger Condition:**
  - Look across `top_1`, `top_2`, and `top_3` predictions.
  - If `top_1` is **not** hazardous (`categories[top_1].is_hazardous == false`), check `top_2` and `top_3`.
  - If any candidate in `[top_2, top_3]` has `categories[candidate].is_hazardous == true` **and** `candidate.confidence >= 0.10` (configurable `HAZARD_CAUTION_THRESHOLD`):
    - Set `hazardous_caution = true` and attach the matching hazardous category key(s) plus their regional `warning` string from `disposal_guidance.yaml`.
  - **Note:** This rule also runs when the primary outcome was downgraded to `unsure`, so the user is still warned if an ambiguous photo might contain a battery, e-waste, chemical, or sharp.
- **Behavior:**
  - UI renders a high-contrast Amber/Red caution alert above the disposal steps: *"Caution: This item may be [Hazardous Category] ([confidence%]). Do not place in household bins if it contains electronics, batteries, chemicals, or sharps."* alongside the hazardous category's exact YAML `warning`.
  - If `top_1` itself is hazardous (`is_hazardous == true`), the primary card displays the regional `warning` as a mandatory high-severity safety alert.

---

## 6. India Default Bin Scheme & Swappable Regional Profiles

### 6.1 India Default (`india`)
Aligned with **Swachh Bharat Mission / Solid Waste Management (SWM) Rules, 2016**, **E-Waste (Management) Rules, 2022**, and **Battery Waste Management Rules, 2022**:
- **Blue (`#2563EB`) — Dry / Recyclable Waste:** `plastic`, `paper`, `cardboard`, `metal`, `glass` (with mandatory broken-shard wrapping safety note), clean `textile`, and non-hazardous dry `other`.
- **Green (`#16A34A`) — Wet / Biodegradable Waste:** `organic` kitchen scraps and garden waste.
- **Red (`#DC2626`) — Domestic Hazardous / Biomedical-Sanitary Stream:** `hazardous` (chemicals, paints, CFL/tube lights) and `medical` (puncture-proof sharps container; sanitary waste wrapped & marked Red per SWM Rules 2016).
- **Purple (`#7C3AED`) — Authorized E-Waste / Battery Drop-off:** `e-waste` and `battery` (strictly segregated from household wet/dry bins).
- **Grey (`#64748B`) — Unsure / Manual Verification:** `unsure`.

### 6.2 Swappable Regional Profiles Comparison

| Category | `india` (Default) | `eu` (EU / Germany) | `us` (United States) |
|---|---|---|---|
| `plastic` | Blue (`#2563EB`) Dry Bin | Yellow (`#CA8A04`) Gelbe Tonne | Blue (`#2563EB`) Single-Stream |
| `paper` | Blue (`#2563EB`) Dry Bin | Blue (`#2563EB`) Blaue Tonne | Blue (`#2563EB`) Single-Stream |
| `cardboard` | Blue (`#2563EB`) Dry Bin | Blue (`#2563EB`) Blaue Tonne | Blue (`#2563EB`) Single-Stream |
| `glass` | Blue (`#2563EB`) Dry Bin | Green/White (`#059669`) Glass Bank | Blue (`#2563EB`) or Glass Drop-off |
| `metal` | Blue (`#2563EB`) Dry Bin | Yellow (`#CA8A04`) Gelbe Tonne | Blue (`#2563EB`) Single-Stream |
| `organic` | Green (`#16A34A`) Wet Bin | Brown (`#92400E`) Biotonne | Green (`#16A34A`) Organics/Compost |
| `textile` | Blue (`#2563EB`) Dry / Donate | Orange (`#EA580C`) Altkleidercontainer | Teal (`#0D9488`) Textile Reuse/Drop-off |
| `e-waste` | Purple (`#7C3AED`) E-Waste Drop-off | Purple (`#7C3AED`) Wertstoffhof / Retail | Purple (`#7C3AED`) E-Stewards / R2 |
| `battery` | Purple (`#7C3AED`) Battery Drop-off | Purple (`#7C3AED`) Retail Box / Wertstoffhof | Purple (`#7C3AED`) Call2Recycle / HHW |
| `hazardous` | Red (`#DC2626`) Domestic Hazardous | Red (`#DC2626`) Schadstoffmobil | Red (`#DC2626`) HHW Facility |
| `medical` | Red (`#DC2626`) Biomedical / Sanitary | Red (`#DC2626`) Sharps / Pharmacy | Red (`#DC2626`) FDA Sharps / DEA |
| `other` | Blue (`#2563EB`) Dry / Reject | Dark Grey (`#374151`) Restmüll | Dark Grey (`#374151`) Landfill Trash |
| `unsure` | Grey (`#64748B`) Retake / Verify | Grey (`#64748B`) Retake / Verify | Grey (`#64748B`) Retake / Verify |

### 6.3 Exact Schema of `knowledge/disposal_guidance.yaml`

```yaml
version: "1.0"                 # string
default_region: "india"        # string (must exist under regions)

categories:                    # dict of all 13 canonical keys
  <category_key>:
    label: string              # human-readable category name
    is_hazardous: boolean      # true for e-waste, battery, hazardous, medical
    description: string        # concise material scope
    examples: list[string]     # representative items

regions:                       # dict of region_id -> RegionProfile
  <region_id>:                 # "india", "eu", "us"
    label: string              # full display name for region selector
    description: string        # regulatory / municipal summary
    categories:                # dict containing ALL 13 canonical category keys
      <category_key>:
        bin_name: string       # short clear bin / drop-off name
        bin_color: string      # human color name (e.g. "Blue", "Green", "Red")
        bin_hex: string        # valid 7-char hex code (#RRGGBB) for UI badge
        steps: list[string]    # 2 to 4 short, actionable, safe disposal steps
        warning: string | null # non-empty for battery/e-waste/hazardous/medical/glass; null otherwise
```

---

## 7. Privacy & Data Handling Guarantees

1. **EXIF & GPS Metadata Stripping:**
   - Upon receiving an image (either client-side canvas re-export or server-side PIL decode), all EXIF, GPS coordinates, camera model, timestamp, IPTC, and XMP tags are stripped immediately in memory before passing pixels to the model.
2. **Zero Image Storage:**
   - Uploaded or captured photos exist **only in volatile RAM** for the lifetime of the classification HTTP request.
   - No raw images, thumbnails, base64 payloads, or image hashes are ever written to local disk, temporary files, object storage, application logs, or analytics databases.
3. **Zero Third-Party Image/LLM Leakage:**
   - Vision inference executes locally within the application runtime; images and classification results are never forwarded to external generative LLM APIs.
4. **Minimal Non-PII Telemetry (Optional):**
   - If aggregate health metrics are logged, only anonymized counters (e.g., request count, latency, predicted category name, region ID) may be recorded—never image bytes, filenames, IP addresses, or location tags.

---

## 8. UX & Functional Acceptance Criteria

- [ ] **AC-1 (Complete 13-Category Coverage):** API and UI support all 13 canonical category keys (`plastic`, `paper`, `cardboard`, `glass`, `metal`, `organic`, `textile`, `e-waste`, `battery`, `hazardous`, `medical`, `other`, `unsure`) with zero missing keys.
- [ ] **AC-2 (Zero Runtime LLM Dependency):** Disposal bin, steps, and warnings load deterministically from `knowledge/disposal_guidance.yaml` at startup/request time with no LLM calls.
- [ ] **AC-3 (Default + Swappable Regions):** `india` loads as default region on startup; switching to `eu` or `us` updates the displayed bin badge, hex color, steps, and warnings immediately across all 13 categories.
- [ ] **AC-4 (Low-Confidence Fallback):** Predictions below `CONFIDENCE_THRESHOLD` (default `0.55`), ambiguous ties, or explicit `unsure` predictions render the Grey (`#64748B`) **"Unsure, please retake the photo"** state with framing guidance.
- [ ] **AC-5 (Top-3 Hazardous Caution):** When `top_1` is non-hazardous but `top_2` or `top_3` is hazardous (`e-waste`, `battery`, `hazardous`, `medical`) with confidence `>= 0.10`, a prominent caution alert displays the hazardous candidate and its safety warning.
- [ ] **AC-6 (Mandatory Safety Warnings):** `e-waste`, `battery`, `hazardous`, `medical`, and `glass` always render non-empty, domain-accurate safety warnings (e.g., tape battery terminals, never crush CFLs, puncture-proof sharps container, wrap broken glass).
- [ ] **AC-7 (Privacy Compliance):** Automated tests verify that uploaded JPEGs containing GPS/EXIF metadata have all metadata stripped before inference and that zero image files are persisted on disk after requests complete.
- [ ] **AC-8 (UI Readability & Accessibility):** Bin badges use the exact `bin_hex` from YAML with high-contrast text, clear color + text labels (never color-only), and mobile-friendly upload/camera controls.
