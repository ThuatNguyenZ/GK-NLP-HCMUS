"""B2 — align block giữa các engine theo TỪNG trang (Lai: IoU + similarity + containment).

- Ghép cặp theo IoU của bbox_norm với engine reference.
- Ca mơ hồ (nhiều ứng viên IoU gần nhau) -> dùng độ giống chuỗi (difflib) để chọn.
- Containment: 1 block reference LỚN chứa NHIỀU block nhỏ engine kia
  (do cắt block khác nhau) -> gộp các block nhỏ thành 1 candidate.
- Block không match -> candidate 1 phần tử (B3 sẽ cờ needs_review).
"""
from __future__ import annotations

from difflib import SequenceMatcher

from .geometry import iou, coverage
from .schema import PageBlock, Candidate


def _ratio(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def align_page(page_idx: int, sources_blocks: dict, reference_source: str,
               iou_thr: float = 0.5, sim_delta: float = 0.05,
               cover_thr: float = 0.6) -> list:
    ref_blocks = sources_blocks.get(reference_source, [])
    others = {s: list(bl) for s, bl in sources_blocks.items()
              if s != reference_source}
    consumed = {s: set() for s in others}
    page_blocks: list = []

    for i, rb in enumerate(ref_blocks):
        cands = [Candidate.from_block(rb)]
        for s, blist in others.items():
            scored = [(j, iou(rb.bbox_norm, ob.bbox_norm))
                      for j, ob in enumerate(blist) if j not in consumed[s]]
            scored = [t for t in scored if t[1] >= iou_thr]
            if not scored:
                continue
            scored.sort(key=lambda t: -t[1])
            top = scored[0][1]
            close = [j for j, v in scored if top - v <= sim_delta]
            if len(close) > 1:        # mơ hồ -> similarity text quyết
                j = max(close, key=lambda j: _ratio(rb.content, blist[j].content))
            else:
                j = scored[0][0]
            consumed[s].add(j)
            cands.append(Candidate.from_block(blist[j]))
        page_blocks.append(PageBlock(
            block_id=f"p{page_idx}_b{i}", type=rb.type, order=i,
            bbox_norm=rb.bbox_norm, candidates=cands))

    # CONTAINMENT: block reference chưa có candidate từ engine s, thử gộp các
    # block nhỏ của s nằm gọn (>=cover_thr) trong nó -> 1 candidate gộp.
    for pb in page_blocks:
        have = {c.source for c in pb.candidates}
        for s, blist in others.items():
            if s in have:
                continue
            inside = [(j, ob) for j, ob in enumerate(blist)
                      if j not in consumed[s]
                      and coverage(ob.bbox_norm, pb.bbox_norm) >= cover_thr]
            if len(inside) < 2:          # chỉ gộp khi có >=2 block nhỏ (ca tách/gộp)
                continue
            inside.sort(key=lambda t: (t[1].bbox_norm[1], t[1].bbox_norm[0]))
            for j, _ in inside:
                consumed[s].add(j)
            merged = " ".join(ob.content for _, ob in inside)
            pb.candidates.append(Candidate(s, merged, pb.bbox_norm, None))

    # CONTAINMENT NGƯỢC: 1 block engine kia LỚN chứa >=2 block reference nhỏ
    # (vd MinerU gộp cả bảng thành 1 block, PaddleOCR tách nhiều ô) -> gộp ref, ghép với nó.
    for s, blist in others.items():
        for j, ob in enumerate(blist):
            if j in consumed[s]:
                continue
            contained = [pb for pb in page_blocks
                         if len(pb.candidates) == 1
                         and pb.candidates[0].source == reference_source
                         and coverage(pb.bbox_norm, ob.bbox_norm) >= cover_thr]
            if len(contained) < 2:
                continue
            contained.sort(key=lambda pb: (pb.bbox_norm[1], pb.bbox_norm[0]))
            merged = " ".join(pb.candidates[0].content for pb in contained)
            consumed[s].add(j)
            for pb in contained:
                page_blocks.remove(pb)
            page_blocks.append(PageBlock(
                block_id=contained[0].block_id, type=contained[0].type,
                order=contained[0].order, bbox_norm=ob.bbox_norm,
                candidates=[Candidate(reference_source, merged, ob.bbox_norm, None),
                            Candidate.from_block(ob)]))

    # block của engine khác không match reference -> đứng riêng
    extra = len(ref_blocks)
    for s, blist in others.items():
        for j, ob in enumerate(blist):
            if j in consumed[s]:
                continue
            page_blocks.append(PageBlock(
                block_id=f"p{page_idx}_x{extra}", type=ob.type, order=None,
                bbox_norm=ob.bbox_norm, candidates=[Candidate.from_block(ob)]))
            extra += 1
    return page_blocks
