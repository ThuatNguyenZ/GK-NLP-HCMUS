"""Adapter MinerU (hybrid_ocr): mỗi batch 24 trang.

Dùng *_model.json vì bbox đã CHUẨN HOÁ [0-1] sẵn + có content + label (giống PaddleOCR).
(content_list_v2 có bbox ở hệ toạ độ khác page_size -> không chuẩn hoá đúng được.)

- model.json = list 24 trang, mỗi trang list block {type, bbox([0-1]), content}
- block type "ocr_text" (text rỗng) -> BỎ
- global_page = (batch_start_1indexed - 1) + local_idx
"""
from __future__ import annotations

import glob
import json
import os
import re

from ..schema import Block

TYPE_MAP = {
    "doc_title": "title",
    "paragraph_title": "subtitle",
    "text": "text",
    "index": "text",       # trang mục lục -> giữ như text
    "table": "text",       # bảng -> giữ text (align/vote có thể lệch, sẽ cờ review)
    "page_number": "page_number",
    "number": "page_number",
    "header": "header",
    "footer": "footer",
    "footnote": "footnote",
    "image": "image",
    "aside_text": "aside_text",
}
SKIP = {"ocr_text"}


def _round(bbox, n=3):
    return [round(v, n) for v in bbox]


class MinerUAdapter:
    source = "mineru-hybrid"

    def __init__(self, tap_dir: str):
        # tap_dir = "MinerU/<tên tập>"  (chứa các thư mục pages_XXXX-YYYY)
        self.tap_dir = tap_dir

    def read(self):
        blocks_by_page, dims_by_page = {}, {}
        for batch in sorted(glob.glob(os.path.join(self.tap_dir, "pages_*"))):
            m = re.search(r"pages_(\d+)-(\d+)", os.path.basename(batch))
            if not m:
                continue
            start = int(m.group(1))                     # 1-indexed
            modelp = glob.glob(os.path.join(batch, "hybrid_ocr", "*_model.json"))
            if not modelp:
                continue
            pages = json.load(open(modelp[0], encoding="utf-8"))
            for local, page in enumerate(pages):
                g = (start - 1) + local
                dims_by_page[g] = (None, None)          # model.json không lưu pixel dims
                blocks = []
                for blk in page:
                    t = blk.get("type")
                    if t in SKIP:
                        continue
                    blocks.append(Block(
                        type=TYPE_MAP.get(t, t),
                        content=blk.get("content") or "",
                        bbox_norm=_round(blk["bbox"]),
                        source=self.source,
                        layout_score=None,
                    ))
                blocks_by_page[g] = blocks
        return blocks_by_page, dims_by_page
