"""B1 — gọi các adapter, gom block theo global_page cho từng engine.

Trả về:
- per_page: {global_page -> {source -> list[Block]}}
- ref_dims: {global_page -> (w, h)} theo engine reference (dùng cho width/height output)
"""
from __future__ import annotations


def normalize_all(adapters, reference_source: str):
    per_page: dict = {}
    ref_dims: dict = {}
    for ad in adapters:
        blocks_by_page, dims_by_page = ad.read()
        for g, blks in blocks_by_page.items():
            per_page.setdefault(g, {})[ad.source] = blks
        if ad.source == reference_source:
            ref_dims = dims_by_page
    return per_page, ref_dims
