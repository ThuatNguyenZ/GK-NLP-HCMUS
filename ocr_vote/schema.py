"""Kiểu dữ liệu chung cho pipeline nhánh 1 (B1→B3).

Đầu ra JSONL khớp schema mẫu: optimized_output/samples/page_sample_voting.json
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Optional

# Các type block sau khi thống nhất giữa các engine
KEEP_TYPES = {"text", "title", "subtitle"}          # B1.5 giữ
DROP_TYPES = {"header", "footer", "page_number",     # B1.5 bỏ
              "image", "aside_text", "footnote"}

BBox = list  # [x1, y1, x2, y2] đã chuẩn hoá [0-1]


@dataclass
class Block:
    """1 block từ 1 engine sau khi normalize (B1)."""
    type: str
    content: str
    bbox_norm: BBox
    source: str
    layout_score: Optional[float] = None


@dataclass
class Candidate:
    """1 phương án của 1 engine cho 1 vị trí block (sau align B2)."""
    source: str
    content: str
    bbox_norm: BBox
    layout_score: Optional[float] = None

    @classmethod
    def from_block(cls, b: Block) -> "Candidate":
        return cls(source=b.source, content=b.content,
                   bbox_norm=b.bbox_norm, layout_score=b.layout_score)


@dataclass
class PageBlock:
    """1 block đã gom nhiều engine + kết quả vote (B2+B3)."""
    block_id: str
    type: str
    order: Optional[int]
    bbox_norm: BBox
    candidates: list = field(default_factory=list)          # list[Candidate]
    voted_content: Optional[str] = None
    vote_meta: dict = field(default_factory=dict)

    def to_json(self) -> dict:
        return {
            "block_id": self.block_id,
            "type": self.type,
            "order": self.order,
            "bbox_norm": self.bbox_norm,
            "candidates": [asdict(c) for c in self.candidates],
            "voted_content": self.voted_content,
            "vote_meta": self.vote_meta,
        }


@dataclass
class Page:
    """1 trang đầu ra."""
    page_index: int
    width: int
    height: int
    blocks: list = field(default_factory=list)              # list[PageBlock]
    page_type: Optional[str] = None
    fascicle: Optional[str] = None

    def to_json(self) -> dict:
        return {
            "page_index": self.page_index,
            "width": self.width,
            "height": self.height,
            "page_type": self.page_type,
            "fascicle": self.fascicle,
            "blocks": [b.to_json() for b in self.blocks],
        }
