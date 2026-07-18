"""B3 — vote char-level + tie-break reference.

Milestone 2 engine:
- Mọi candidate giống nhau  -> voted = chuỗi đó, agreement=1.0, needs_review=(n<2).
- Khác nhau                 -> tie-break lấy engine reference (PaddleOCR); phụ: layout_score
                              cao hơn nếu không có reference. needs_review=True.
- agreement = trung bình tỉ lệ giống (SequenceMatcher) của các candidate khác so với chuỗi được chọn.

TODO (khi có >=3 engine): thay tie-break bằng bỏ phiếu ĐA SỐ theo từng ký tự (ROVER thực thụ).
"""
from __future__ import annotations

from difflib import SequenceMatcher


def _pick_reference(candidates, reference_source):
    for c in candidates:
        if c.source == reference_source:
            return c
    # không có reference -> chọn layout_score cao nhất, rồi tới candidate đầu
    return max(candidates, key=lambda c: (c.layout_score or -1.0))


def vote(pb, reference_source: str) -> None:
    contents = [c.content for c in pb.candidates]
    n = len(pb.candidates)

    if all(c == contents[0] for c in contents):
        pb.voted_content = contents[0]
        pb.vote_meta = {"method": "char-majority", "n_sources": n,
                        "agreement": 1.0, "needs_review": n < 2}
        return

    chosen = _pick_reference(pb.candidates, reference_source)
    others = [c for c in pb.candidates if c is not chosen]
    ratios = [SequenceMatcher(None, chosen.content, c.content).ratio()
              for c in others]
    agreement = round(sum(ratios) / len(ratios), 3) if ratios else 1.0
    pb.voted_content = chosen.content
    pb.vote_meta = {"method": "char-majority", "n_sources": n,
                    "agreement": agreement, "needs_review": True}
