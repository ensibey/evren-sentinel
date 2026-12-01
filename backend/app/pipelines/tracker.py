"""Lightweight IoU object tracker and ROI polygon geometry helpers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Sequence, Tuple


def compute_iou(a: Sequence[float], b: Sequence[float]) -> float:
    """Compute IoU between two normalized [x1, y1, x2, y2] bounding boxes."""
    ax1, ay1, ax2, ay2 = a[:4]
    bx1, by1, bx2, by2 = b[:4]
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    if inter <= 0.0:
        return 0.0
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = area_a + area_b - inter
    return inter / union if union > 0.0 else 0.0


def point_in_polygon(x: float, y: float, polygon: Sequence[Tuple[float, float]]) -> bool:
    """Ray-casting point-in-polygon check for normalized [0..1] ROI polygons."""
    if not polygon or len(polygon) < 3:
        return True
    inside = False
    n = len(polygon)
    j = n - 1
    for i in range(n):
        xi, yi = polygon[i]
        xj, yj = polygon[j]
        intersect = ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-9) + xi)
        if intersect:
            inside = not inside
        j = i
    return inside


def box_in_roi(bbox: Sequence[float], polygon: Sequence[Tuple[float, float]]) -> bool:
    """Check whether the center of a [x1, y1, x2, y2] box lies inside the ROI polygon."""
    if not polygon or len(polygon) < 3:
        return True
    cx = (bbox[0] + bbox[2]) / 2.0
    cy = (bbox[1] + bbox[3]) / 2.0
    return point_in_polygon(cx, cy, polygon)


@dataclass
class _TrackState:
    track_id: int
    label: str
    bbox: List[float]
    missed: int = 0


class IoUTracker:
    """Greedy IoU tracker assigning stable track IDs across sequential frames."""

    def __init__(self, iou_threshold: float = 0.30, max_missed: int = 8):
        self.iou_threshold = iou_threshold
        self.max_missed = max_missed
        self._next_id = 1
        self._tracks: Dict[int, _TrackState] = {}

    def update(self, detections: List[Dict]) -> List[Dict]:
        used_tracks = set()
        results: List[Dict] = []

        for det in detections:
            best_tid = None
            best_iou = self.iou_threshold
            for tid, st in self._tracks.items():
                if tid in used_tracks or st.label != det["tr_label"]:
                    continue
                score = compute_iou(det["bbox"], st.bbox)
                if score >= best_iou:
                    best_iou = score
                    best_tid = tid

            if best_tid is None:
                best_tid = self._next_id
                self._next_id += 1
            used_tracks.add(best_tid)
            self._tracks[best_tid] = _TrackState(
                track_id=best_tid,
                label=det["tr_label"],
                bbox=list(det["bbox"]),
                missed=0,
            )
            enriched = dict(det)
            enriched["track_id"] = best_tid
            results.append(enriched)

        stale = []
        for tid, st in self._tracks.items():
            if tid not in used_tracks:
                st.missed += 1
                if st.missed > self.max_missed:
                    stale.append(tid)
        for tid in stale:
            del self._tracks[tid]

        return results
