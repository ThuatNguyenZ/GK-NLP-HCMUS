"""Tiện ích hình học: chuẩn hoá bbox + IoU."""
from __future__ import annotations


def normalize(bbox, w: int, h: int, ndigits: int = 3) -> list:
    """[x1,y1,x2,y2] pixel -> [0-1] theo (w,h)."""
    x1, y1, x2, y2 = bbox
    return [round(x1 / w, ndigits), round(y1 / h, ndigits),
            round(x2 / w, ndigits), round(y2 / h, ndigits)]


def iou(a, b) -> float:
    """IoU của 2 bbox [x1,y1,x2,y2] (cùng hệ toạ độ)."""
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0:
        return 0.0
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def coverage(a, b) -> float:
    """Tỉ lệ diện tích của a nằm trong b (= inter / area(a)).

    coverage(nhỏ, lớn) ~ 1 nghĩa là block nhỏ nằm gọn trong block lớn.
    """
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    iw = max(0.0, min(ax2, bx2) - max(ax1, bx1))
    ih = max(0.0, min(ay2, by2) - max(ay1, by1))
    inter = iw * ih
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    return inter / area_a if area_a > 0 else 0.0
