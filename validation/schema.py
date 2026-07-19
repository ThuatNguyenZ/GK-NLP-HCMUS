"""Kiểu dữ liệu chung cho package validation (Stage 1 + Stage 2)."""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Optional


@dataclass
class FascicleMatch:
    """Stage 1 — 1 quyển Hán (`juan`) đã khớp với 1 khối entry Việt liên tục."""
    juan: int
    entry_ids: list                      # id các content unit Việt (type=entry) thuộc quyển này, theo thứ tự
    han_chars: int
    viet_chars: int
    ratio: Optional[float]               # viet_chars / han_chars
    match_method: str                    # "header-anchor" | "ratio-split"
    n_groups: int                        # han.fascicles[].n_groups (multi-tháng)
    opening_date: Optional[dict]
    flags: list = field(default_factory=list)   # cảnh báo: "ratio_outlier", "no_date_match"...

    def to_json(self) -> dict:
        return asdict(self)


@dataclass
class VolumeReport:
    """Stage 1 — báo cáo đối chiếu Hán/Việt cho 1 tập."""
    volume: int
    n_juan: int
    n_matched: int
    n_header_anchor: int
    n_ratio_split: int
    ratio_median: Optional[float]
    ratio_stdev: Optional[float]
    matches: list                        # list[FascicleMatch]
    skipped_front_matter_ids: list = field(default_factory=list)

    def to_json(self) -> dict:
        d = asdict(self)
        d["matches"] = [m.to_json() if isinstance(m, FascicleMatch) else m
                        for m in self.matches]
        return d


@dataclass
class EntryPair:
    """Stage 2 — 1 cặp câu song ngữ Hán/Việt đã ghép, sẵn sàng xuất.

    `han_text`/`viet_text` là mức CÂU (sau tách câu phía Việt + cắt Hán theo tỷ lệ).
    """
    juan: int
    han_text: str
    viet_text: str
    alignment_method: str                # "anchor+ratio" | "ratio-only"
    needs_review: bool
    viet_entry_id: Optional[str] = None
    viet_sent_index: Optional[int] = None  # thứ tự câu trong entry gốc
    pair_id: Optional[str] = None          # gán ở pipeline: "{matacpham}-{NNNN}"

    def to_json(self) -> dict:
        return asdict(self)
