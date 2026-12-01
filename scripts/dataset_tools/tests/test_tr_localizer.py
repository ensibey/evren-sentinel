"""Unit tests for tr_localizer.py."""

from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tr_localizer import localize_zip  # noqa: E402


def test_localize_yolo_zip_to_turkish(tmp_path: Path):
    in_zip = tmp_path / "in_yolo.zip"
    out_zip = tmp_path / "out_tr.zip"
    with zipfile.ZipFile(in_zip, "w") as z:
        z.writestr("data.yaml", "names: ['fire', 'smoke']\nnc: 2\n")
        z.writestr("images/train/a.jpg", b"fakejpg1")
        z.writestr("labels/train/a.txt", "0 0.5 0.5 0.2 0.2\n1 0.2 0.2 0.1 0.1\n")
        z.writestr("images/val/b.jpg", b"fakejpg2")
        z.writestr("labels/val/b.txt", "1 0.4 0.4 0.3 0.3\n")
        # Unlabeled image should be dropped automatically
        z.writestr("images/train/unlabeled.jpg", b"dropme")

    stats = localize_zip(in_zip, out_zip)
    assert stats["images"] == 2
    assert stats["boxes"] == 3
    assert set(stats["classes"]) == {"duman", "yangin"}

    with zipfile.ZipFile(out_zip, "r") as z:
        y = yaml.safe_load(z.read("data.yaml"))
        assert set(y["names"].values()) == {"duman", "yangin"}
        assert len([n for n in z.namelist() if n.startswith("images/")]) == 2


def test_localize_coco_zip_to_turkish(tmp_path: Path):
    in_zip = tmp_path / "in_coco.zip"
    out_zip = tmp_path / "out_tr_coco.zip"
    coco = {
        "categories": [{"id": 1, "name": "no-hardhat"}, {"id": 2, "name": "hardhat"}],
        "images": [{"id": 10, "file_name": "img1.jpg", "width": 100, "height": 100}],
        "annotations": [{"id": 1, "image_id": 10, "category_id": 1, "bbox": [10, 20, 40, 40]}],
    }
    with zipfile.ZipFile(in_zip, "w") as z:
        z.writestr("_annotations.coco.json", json.dumps(coco))
        z.writestr("img1.jpg", b"fakejpg")

    stats = localize_zip(in_zip, out_zip)
    assert stats["images"] == 1
    assert stats["classes"] == ["baretsiz"]
