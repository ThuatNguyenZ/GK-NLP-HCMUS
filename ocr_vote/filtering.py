"""B1.5 — lọc theo type (per-engine): giữ text/title/subtitle, bỏ phần còn lại.

Bỏ: header, footer, page_number, image, aside_text, footnote.
Áp dụng độc lập từng engine (bất đồng type -> block 1-candidate ở B2 -> needs_review).
"""
from __future__ import annotations

from .schema import KEEP_TYPES


def filter_blocks(per_page: dict) -> dict:
    out: dict = {}
    for g, by_source in per_page.items():
        out[g] = {
            src: [b for b in blocks if b.type in KEEP_TYPES]
            for src, blocks in by_source.items()
        }
    return out
