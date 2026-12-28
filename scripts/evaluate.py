#!/usr/bin/env python3
"""
Batch evaluation script.

Usage:
    uv run python scripts/evaluate.py --images-dir /path/to/labeled_images

The images directory must contain a labels.json file with this structure:
{
  "image_filename.jpg": {
    "signs": ["twisted_neck", "swollen_face"],   // empty list = healthy
    "cant_tell": false
  },
  ...
}

Targets:
  - Recall  ≥ 90% per sign
  - Precision ≥ 60% per sign
  - cant_tell rate < 20%
"""
from __future__ import annotations

import argparse
import asyncio
import json
import pathlib
import sys
from collections import defaultdict
from typing import Any

# Allow running from project root with: uv run python scripts/evaluate.py
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

from app.services import gemini, images

SIGNS = [
    "drooping_wing",
    "hunched_posture",
    "closed_or_swollen_eye",
    "swollen_face",
    "discolored_comb_or_wattle",
    "twisted_neck",
    "ruffled_feathers",
]


async def evaluate(images_dir: pathlib.Path) -> None:
    labels_path = images_dir / "labels.json"
    if not labels_path.exists():
        sys.exit(f"labels.json not found in {images_dir}")

    labels: dict[str, Any] = json.loads(labels_path.read_text())
    image_files = [f for f in images_dir.iterdir() if f.suffix.lower() in (".jpg", ".jpeg", ".png")]
    if not image_files:
        sys.exit("No image files found")

    tp: dict[str, int] = defaultdict(int)
    fp: dict[str, int] = defaultdict(int)
    fn: dict[str, int] = defaultdict(int)
    cant_tell_count = 0
    total = 0

    for img_path in sorted(image_files):
        label = labels.get(img_path.name)
        if label is None:
            print(f"[skip] {img_path.name} — no label")
            continue

        total += 1
        raw = img_path.read_bytes()
        try:
            analysis_jpeg, _ = images.prepare(raw)
        except ValueError as e:
            print(f"[error] {img_path.name}: {e}")
            continue

        try:
            result = await gemini.screen_image(analysis_jpeg)
        except Exception as e:
            print(f"[error] {img_path.name}: Gemini failed — {e}")
            continue

        if result.status == "cant_tell":
            cant_tell_count += 1
            print(f"[cant_tell] {img_path.name}")
            continue

        predicted_signs = {sign for bird in result.flagged_birds for sign in bird.signs}
        ground_truth = set(label.get("signs", []))

        for sign in SIGNS:
            pred = sign in predicted_signs
            true = sign in ground_truth
            if pred and true:
                tp[sign] += 1
            elif pred and not true:
                fp[sign] += 1
            elif not pred and true:
                fn[sign] += 1

        print(
            f"[ok] {img_path.name}: pred={sorted(predicted_signs)} true={sorted(ground_truth)}"
        )

    if total == 0:
        print("No labeled images evaluated.")
        return

    print("\n" + "=" * 60)
    print(f"{'Sign':<30} {'Recall':>8} {'Precision':>10}")
    print("-" * 60)

    all_recall = []
    all_precision = []

    for sign in SIGNS:
        recall = tp[sign] / (tp[sign] + fn[sign]) if (tp[sign] + fn[sign]) > 0 else float("nan")
        precision = tp[sign] / (tp[sign] + fp[sign]) if (tp[sign] + fp[sign]) > 0 else float("nan")
        flag_r = "⚠" if recall < 0.9 and not (recall != recall) else " "
        flag_p = "⚠" if precision < 0.6 and not (precision != precision) else " "
        r_str = f"{recall:.0%}" if recall == recall else "  —  "
        p_str = f"{precision:.0%}" if precision == precision else "  —  "
        print(f"{sign:<30} {flag_r}{r_str:>7} {flag_p}{p_str:>9}")
        if recall == recall:
            all_recall.append(recall)
        if precision == precision:
            all_precision.append(precision)

    print("=" * 60)
    cant_tell_rate = cant_tell_count / total
    ct_flag = "⚠" if cant_tell_rate >= 0.2 else " "
    print(f"cant_tell rate:  {ct_flag}{cant_tell_rate:.0%}  ({cant_tell_count}/{total})")
    if all_recall:
        print(f"Mean recall:      {sum(all_recall)/len(all_recall):.0%}")
    if all_precision:
        print(f"Mean precision:   {sum(all_precision)/len(all_precision):.0%}")
    print()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate Flock Check accuracy")
    parser.add_argument("--images-dir", required=True, type=pathlib.Path)
    args = parser.parse_args()
    asyncio.run(evaluate(args.images_dir))
