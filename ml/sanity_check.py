"""Sanity check and benchmark script for all three ML classifier backends."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from ml.base import CANONICAL_CATEGORY_SET
from ml.preprocess import ALLOWED_IMAGE_FORMATS, strip_exif_and_validate
from ml.registry import SUPPORTED_BACKENDS, create_classifier

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SAMPLES_DIR = REPO_ROOT / "tests" / "samples"
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"}
_EXT_TO_MIME = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".bmp": "image/bmp",
    ".gif": "image/gif",
}


def _infer_expected_category(image_path: Path, samples_root: Path) -> str | None:
    rel_parts = image_path.relative_to(samples_root).parts
    if len(rel_parts) > 1:
        parent_name = rel_parts[0].lower().replace("_", "-")
        if parent_name in CANONICAL_CATEGORY_SET:
            return parent_name

    stem = image_path.stem.lower()
    if stem.startswith("sample_"):
        stem = stem[len("sample_") :]
    prefix = stem.split("_", 1)[0]
    aliases = {
        "ewaste": "e-waste",
        "e-waste": "e-waste",
    }
    candidate = aliases.get(prefix, prefix)
    if candidate in CANONICAL_CATEGORY_SET:
        return candidate
    return None


def _discover_samples(samples_dir: Path) -> list[tuple[Path, str | None]]:
    if not samples_dir.exists():
        return []
    files = sorted(
        path
        for path in samples_dir.rglob("*")
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    )
    return [(path, _infer_expected_category(path, samples_dir)) for path in files]


def run_sanity_check(
    samples_dir: Path,
    backends: tuple[str, ...] = SUPPORTED_BACKENDS,
    config_path: Path | None = None,
) -> dict[str, Any]:
    """Run all configured backends over sample images and collect real metrics."""
    samples = _discover_samples(samples_dir)
    if not samples:
        raise FileNotFoundError(
            f"No sample images ({sorted(ALLOWED_IMAGE_FORMATS)}) found in {samples_dir}."
        )

    summary: dict[str, Any] = {
        "samples_dir": str(samples_dir),
        "sample_count": len(samples),
        "backends": {},
    }

    for backend in backends:
        classifier = create_classifier(
            backend_override=backend,
            config_path=config_path,
            lazy=False,
        )
        records: list[dict[str, Any]] = []
        evaluated = 0
        correct = 0
        total_ms = 0.0

        for path, expected in samples:
            raw_bytes = path.read_bytes()
            mime = _EXT_TO_MIME.get(path.suffix.lower())
            image = strip_exif_and_validate(raw_bytes, content_type=mime)
            result = classifier.classify(image)
            total_ms += result.inference_ms

            is_correct: bool | None = None
            if expected is not None:
                evaluated += 1
                is_correct = result.category == expected
                if is_correct:
                    correct += 1

            records.append(
                {
                    "file": path.name,
                    "expected": expected,
                    "predicted": result.category,
                    "confidence": round(result.confidence, 4),
                    "is_unsure": result.is_unsure,
                    "hazardous_in_top3": result.hazardous_in_top3,
                    "hazardous_categories_detected": result.hazardous_categories_detected,
                    "inference_ms": round(result.inference_ms, 2),
                    "correct": is_correct,
                    "top_predictions": [
                        {
                            "category": pred.category,
                            "confidence": round(pred.confidence, 4),
                        }
                        for pred in result.top_predictions
                    ],
                }
            )

        accuracy = (correct / evaluated) if evaluated > 0 else None
        mean_ms = total_ms / len(samples)
        summary["backends"][backend] = {
            "model_id": classifier.model_id,
            "evaluated": evaluated,
            "correct": correct,
            "accuracy": round(accuracy, 4) if accuracy is not None else None,
            "mean_inference_ms": round(mean_ms, 2),
            "predictions": records,
        }

    return summary


def _print_table(report: dict[str, Any]) -> None:
    print(f"\nSamples directory: {report['samples_dir']} ({report['sample_count']} images)")
    for backend, stats in report["backends"].items():
        acc_str = (
            f"{stats['correct']}/{stats['evaluated']} ({stats['accuracy'] * 100:.1f}%)"
            if stats["accuracy"] is not None
            else "N/A"
        )
        print(
            f"\n=== Backend: {backend} | Model: {stats['model_id']} | "
            f"Accuracy: {acc_str} | Mean Latency: {stats['mean_inference_ms']:.1f} ms ==="
        )
        header = (
            f"{'File':<36} {'Expected':<11} {'Predicted':<11} "
            f"{'Conf':>6} {'HazTop3':<8} {'ms':>7} {'OK'}"
        )
        print(header)
        print("-" * len(header))
        for rec in stats["predictions"]:
            ok_str = "-" if rec["correct"] is None else ("YES" if rec["correct"] else "NO")
            exp_str = rec["expected"] or "-"
            haz_str = ",".join(rec["hazardous_categories_detected"]) or "-"
            print(
                f"{rec['file']:<36} {exp_str:<11} {rec['predicted']:<11} "
                f"{rec['confidence']:>6.3f} {haz_str:<8} {rec['inference_ms']:>7.1f} {ok_str}"
            )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run ML backend sanity check on sample images.")
    parser.add_argument(
        "--samples-dir",
        type=Path,
        default=DEFAULT_SAMPLES_DIR,
        help="Directory containing labeled sample images.",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Optional path to ml/config.yaml.",
    )
    parser.add_argument(
        "--backends",
        nargs="+",
        choices=SUPPORTED_BACKENDS,
        default=list(SUPPORTED_BACKENDS),
        help="Subset of backends to evaluate.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print full JSON report instead of table.",
    )
    args = parser.parse_args(argv)

    try:
        report = run_sanity_check(
            samples_dir=args.samples_dir,
            backends=tuple(args.backends),
            config_path=args.config,
        )
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        _print_table(report)
        print("\nJSON Summary:")
        compact = {
            backend: {
                "model_id": stats["model_id"],
                "accuracy": stats["accuracy"],
                "correct": stats["correct"],
                "evaluated": stats["evaluated"],
                "mean_inference_ms": stats["mean_inference_ms"],
            }
            for backend, stats in report["backends"].items()
        }
        print(json.dumps(compact, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
