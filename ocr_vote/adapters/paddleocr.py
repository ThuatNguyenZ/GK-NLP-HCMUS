"""Adapter PaddleOCR-VL-1.6: mỗi trang 1 file *_{N}_res.json.

- block: parsing_res_list[] = {block_label, block_content, block_bbox, block_order}
- score: layout_det_res.boxes[] = {label, score, coordinate}  -> khớp bbox lấy layout_score
"""
from __future__ import annotations

import glob
import json
import os
import re

from ..geometry import normalize, iou
from ..schema import Block

TYPE_MAP = {
    "doc_title": "title",
    "paragraph_title": "subtitle",
    "text": "text",
    "abstract": "text",   # PaddleOCR hay gán nhầm body text thành 'abstract'
    "content": "text",     # khối nội dung (vd mục lục) -> giữ như text
    "number": "page_number",
    "header": "header",
    "footer": "footer",
    "footnote": "footnote",
    "image": "image",
    "aside_text": "aside_text",
}


class PaddleOCRAdapter:
    source = "paddleocr-vl-1.6"

    def __init__(self, pdf_dir: str):
        # pdf_dir = ".../<tên tập>.pdf"  (thư mục chứa *_res.json)
        self.pdf_dir = pdf_dir

    def _page_index(self, path: str) -> int:
        m = re.search(r"_(\d+)_res\.json$", os.path.basename(path))
        return int(m.group(1))

    def _score_for(self, bbox, boxes) -> float | None:
        best, best_iou = None, 0.0
        for bx in boxes:
            v = iou(bbox, bx["coordinate"])
            if v > best_iou:
                best, best_iou = bx, v
        return round(best["score"], 4) if best is not None else None

    def read(self):
        blocks_by_page, dims_by_page = {}, {}
        files = glob.glob(os.path.join(self.pdf_dir, "*_res.json"))
        for path in files:
            d = json.load(open(path, encoding="utf-8"))
            pidx = d["page_index"]
            w, h = d["width"], d["height"]
            dims_by_page[pidx] = (w, h)
            boxes = d.get("layout_det_res", {}).get("boxes", [])
            blocks = []
            for b in d["parsing_res_list"]:
                label = b["block_label"]
                bbox = b["block_bbox"]
                blocks.append(Block(
                    type=TYPE_MAP.get(label, label),
                    content=b["block_content"],
                    bbox_norm=normalize(bbox, w, h),
                    source=self.source,
                    layout_score=self._score_for(bbox, boxes),
                ))
            blocks_by_page[pidx] = blocks
        return blocks_by_page, dims_by_page
