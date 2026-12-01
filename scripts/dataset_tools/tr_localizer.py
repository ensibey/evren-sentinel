"""
EVREN Turkish Dataset Localizer (`tr_localizer.py`)
Converts open-licensed YOLO or COCO Detection ZIP datasets into 100% EVREN-compatible
Turkish-labeled YOLO Detection ZIP archives (drops unlabeled items, validates boxes,
remaps classes via evren_sdk.taxonomy, and outputs a health & class-balance report).
"""

from __future__ import annotations

import argparse
import io
import json
import os
import random
import zipfile
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import yaml
from evren_sdk.taxonomy import normalize_label


def _clip01(v: float) -> float:
    return max(0.0, min(1.0, float(v)))


def localize_zip(
    input_zip: str | Path,
    output_zip: str | Path,
    val_ratio: float = 0.2,
    seed: int = 42,
    max_images: Optional[int] = None,
    custom_map: Optional[Dict[str, str]] = None,
) -> Dict[str, object]:
    """
    Convert an input YOLO or COCO ZIP into a clean Turkish-labeled YOLO Detection ZIP.
    Returns summary statistics dict.
    """
    input_zip = Path(input_zip)
    output_zip = Path(output_zip)
    custom_map = {k.lower().strip(): v.lower().strip() for k, v in (custom_map or {}).items()}

    with zipfile.ZipFile(input_zip, "r") as zin:
        entries = [
            e for e in zin.namelist()
            if "__MACOSX/" not in e and not os.path.basename(e).startswith("._")
        ]
        coco_files = [e for e in entries if e.lower().endswith(".json") and "annotations" in e.lower()]
        yaml_files = [e for e in entries if os.path.basename(e).lower() == "data.yaml"]

        samples: List[Tuple[str, bytes, List[Tuple[str, float, float, float, float]], Optional[str]]] = []

        if coco_files:
            # Handle COCO JSON (per split folder or root _annotations.coco.json)
            for cf in coco_files:
                base_dir = os.path.dirname(cf)
                coco = json.loads(zin.read(cf))
                cats = {c["id"]: c["name"] for c in coco.get("categories", [])}
                anns_by_img: Dict[int, List[dict]] = {}
                for a in coco.get("annotations", []):
                    anns_by_img.setdefault(a["image_id"], []).append(a)

                split_hint = None
                low_cf = cf.lower()
                if "train" in low_cf:
                    split_hint = "train"
                elif "val" in low_cf or "valid" in low_cf or "test" in low_cf:
                    split_hint = "val"

                entry_set = set(entries)
                for im in coco.get("images", []):
                    rel = f"{base_dir}/{im['file_name']}" if base_dir else im["file_name"]
                    if rel not in entry_set:
                        # fallback search by basename
                        matches = [e for e in entries if os.path.basename(e) == os.path.basename(im["file_name"])]
                        if not matches:
                            continue
                        rel = matches[0]
                    W = float(im.get("width") or 1)
                    H = float(im.get("height") or 1)
                    boxes = []
                    for a in anns_by_img.get(im["id"], []):
                        raw_cls = str(cats.get(a["category_id"], "unknown"))
                        tr_cls = custom_map.get(raw_cls.lower(), normalize_label(raw_cls)[0])
                        x, y, bw, bh = a["bbox"]
                        cx = _clip01((x + bw / 2.0) / W)
                        cy = _clip01((y + bh / 2.0) / H)
                        nw = max(0.001, _clip01(bw / W))
                        nh = max(0.001, _clip01(bh / H))
                        boxes.append((tr_cls, cx, cy, nw, nh))
                    if boxes:
                        samples.append((os.path.basename(rel), zin.read(rel), boxes, split_hint))

        elif yaml_files or any(e.lower().endswith(".txt") and "labels" in e.lower() for e in entries):
            # Handle YOLO format
            orig_names: Dict[int, str] = {}
            if yaml_files:
                ydata = yaml.safe_load(zin.read(yaml_files[0])) or {}
                raw_names = ydata.get("names", {})
                if isinstance(raw_names, list):
                    orig_names = {i: str(n) for i, n in enumerate(raw_names)}
                elif isinstance(raw_names, dict):
                    orig_names = {int(k): str(v) for k, v in raw_names.items()}

            img_exts = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
            images_by_key: Dict[Tuple[str, str], str] = {}
            labels_by_key: Dict[Tuple[str, str], str] = {}

            for e in entries:
                if e.endswith("/"):
                    continue
                low = e.lower()
                ext = os.path.splitext(low)[1]
                stem = os.path.splitext(os.path.basename(e))[0]
                split_hint = "train" if "/train/" in low or low.startswith("train/") else (
                    "val" if "/val/" in low or "/valid/" in low or low.startswith("val/") or low.startswith("valid/") else ""
                )
                if ext in img_exts:
                    images_by_key[(split_hint, stem)] = e
                elif ext == ".txt" and os.path.basename(low) not in {"classes.txt", "readme.txt"}:
                    labels_by_key[(split_hint, stem)] = e

            for (split_hint, stem), img_path in images_by_key.items():
                lbl_path = labels_by_key.get((split_hint, stem))
                if not lbl_path:
                    # fallback match by stem alone
                    lbl_candidates = [v for (_, st), v in labels_by_key.items() if st == stem]
                    lbl_path = lbl_candidates[0] if lbl_candidates else None
                if not lbl_path:
                    continue
                raw_txt = zin.read(lbl_path).decode("utf-8", errors="ignore")
                boxes = []
                for line in raw_txt.splitlines():
                    parts = line.strip().split()
                    if len(parts) < 5:
                        continue
                    try:
                        cid = int(float(parts[0]))
                        cx, cy, nw, nh = (_clip01(float(parts[1])), _clip01(float(parts[2])), _clip01(float(parts[3])), _clip01(float(parts[4])))
                    except ValueError:
                        continue
                    if nw <= 0.001 or nh <= 0.001:
                        continue
                    raw_cls = orig_names.get(cid, str(cid))
                    tr_cls = custom_map.get(raw_cls.lower(), normalize_label(raw_cls)[0])
                    boxes.append((tr_cls, cx, cy, nw, nh))
                if boxes:
                    samples.append((os.path.basename(img_path), zin.read(img_path), boxes, split_hint or None))
        else:
            raise ValueError(f"Unsupported dataset archive layout in {input_zip}")

        if not samples:
            raise ValueError(f"No valid labeled images found in {input_zip}")

        rng = random.Random(seed)
        if max_images and len(samples) > max_images:
            rng.shuffle(samples)
            samples = samples[:max_images]

        # Build canonical sorted Turkish class list
        tr_classes = sorted({b[0] for _, _, boxes, _ in samples for b in boxes})
        cls_to_id = {c: i for i, c in enumerate(tr_classes)}

        # Determine splits (preserve existing if both train and val present, otherwise 80/20)
        has_both = any(s[3] == "train" for s in samples) and any(s[3] == "val" for s in samples)
        if not has_both:
            rng.shuffle(samples)
            cut = max(1, int(len(samples) * (1.0 - val_ratio)))
            assigned = [("train" if i < cut else "val", s) for i, s in enumerate(samples)]
        else:
            assigned = [(s[3] if s[3] in {"train", "val"} else "train", s) for s in samples]

        counts = Counter()
        split_counts = Counter()
        output_zip.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(output_zip, "w", compression=zipfile.ZIP_STORED) as zout:
            data_yaml = (
                "path: .\n"
                "train: images/train\n"
                "val: images/val\n"
                f"nc: {len(tr_classes)}\n"
                "names:\n"
                + "".join(f"  {i}: {name}\n" for i, name in enumerate(tr_classes))
            )
            zout.writestr("data.yaml", data_yaml)

            for idx, (sp, (fname, img_bytes, boxes, _)) in enumerate(assigned):
                ext = os.path.splitext(fname)[1].lower() or ".jpg"
                stem = f"tr_{sp}_{idx:05d}"
                zout.writestr(f"images/{sp}/{stem}{ext}", img_bytes)
                lines = []
                for tr_cls, cx, cy, nw, nh in boxes:
                    lines.append(f"{cls_to_id[tr_cls]} {cx:.6f} {cy:.6f} {nw:.6f} {nh:.6f}")
                    counts[tr_cls] += 1
                zout.writestr(f"labels/{sp}/{stem}.txt", "\n".join(lines) + "\n")
                split_counts[sp] += 1

    return {
        "output_zip": str(output_zip),
        "images": sum(split_counts.values()),
        "train": split_counts["train"],
        "val": split_counts["val"],
        "boxes": sum(counts.values()),
        "classes": tr_classes,
        "class_counts": dict(counts),
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Localize open YOLO/COCO datasets to EVREN Turkish labels.")
    parser.add_argument("--input", required=True, help="Input ZIP file")
    parser.add_argument("--output", required=True, help="Output Turkish YOLO ZIP path")
    parser.add_argument("--val-ratio", type=float, default=0.2)
    parser.add_argument("--max-images", type=int, default=None)
    parser.add_argument("--map", action="append", default=[], help="Custom class override raw=tr_label")
    args = parser.parse_args(argv)

    custom = {}
    for item in args.map:
        if "=" in item:
            k, v = item.split("=", 1)
            custom[k] = v

    stats = localize_zip(
        input_zip=args.input,
        output_zip=args.output,
        val_ratio=args.val_ratio,
        max_images=args.max_images,
        custom_map=custom,
    )
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
