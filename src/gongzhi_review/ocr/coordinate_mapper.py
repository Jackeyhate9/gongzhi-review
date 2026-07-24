from __future__ import annotations


def scale_bbox(bbox: list[float], source_size: tuple[float, float], target_size: tuple[float, float]) -> list[float]:
    source_w, source_h = source_size
    target_w, target_h = target_size
    if source_w <= 0 or source_h <= 0:
        return bbox
    sx = target_w / source_w
    sy = target_h / source_h
    return [bbox[0] * sx, bbox[1] * sy, bbox[2] * sx, bbox[3] * sy]
