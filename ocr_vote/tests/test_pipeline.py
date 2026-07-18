# -*- coding: utf-8 -*-
"""Test nhánh 1 (B1→B3): unit (không cần data) + golden/integration (cần data thật)."""
import os
import glob
import pytest

from ocr_vote.geometry import normalize, iou
from ocr_vote.schema import Block, Candidate, PageBlock
from ocr_vote.filtering import filter_blocks
from ocr_vote.alignment import align_page
from ocr_vote.voting import vote

REF = "paddleocr-vl-1.6"
OTHER = "mineru-hybrid"

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PADDLE = os.path.join(ROOT, "PaddleOCR-VL-1.6", "Đại Nam Thực Lục tập 4 - Quốc Sử Quán Triều Nguyễn.pdf")
MINERU = os.path.join(ROOT, "MinerU", "Đại Nam Thực Lục tập 4 - Quốc Sử Quán Triều Nguyễn")
has_data = os.path.isdir(PADDLE) and os.path.isdir(MINERU)
needs_data = pytest.mark.skipif(not has_data, reason="cần dữ liệu OCR thật")


# ---------- unit: geom ----------
def test_normalize():
    assert normalize([100, 200, 300, 400], 1000, 1000) == [0.1, 0.2, 0.3, 0.4]


def test_iou_identical_and_disjoint():
    b = [0.1, 0.1, 0.5, 0.5]
    assert iou(b, b) == pytest.approx(1.0)
    assert iou([0, 0, 0.1, 0.1], [0.5, 0.5, 0.6, 0.6]) == 0.0


# ---------- unit: filter ----------
def test_filter_drops_noise():
    blocks = [
        Block("text", "nội dung", [0, 0, 1, 1], REF),
        Block("header", "chạy đầu trang", [0, 0, 1, 0.1], REF),
        Block("footnote", "chú thích", [0, 0.9, 1, 1], REF),
        Block("title", "TIÊU ĐỀ", [0, 0, 1, 0.2], REF),
    ]
    out = filter_blocks({0: {REF: blocks}})[0][REF]
    kept = {b.type for b in out}
    assert kept == {"text", "title"}


# ---------- unit: align ----------
def test_align_two_engines_match():
    ref = [Block("text", "xin chào", [0.1, 0.1, 0.9, 0.2], REF)]
    oth = [Block("text", "xin chao", [0.1, 0.1, 0.9, 0.2], OTHER)]
    pbs = align_page(2, {REF: ref, OTHER: oth}, REF)
    assert len(pbs) == 1 and len(pbs[0].candidates) == 2


def test_align_unmatched_becomes_single():
    ref = [Block("text", "A", [0.0, 0.0, 0.2, 0.1], REF)]
    oth = [Block("text", "B", [0.8, 0.8, 1.0, 0.9], OTHER)]   # xa nhau -> không match
    pbs = align_page(2, {REF: ref, OTHER: oth}, REF)
    assert len(pbs) == 2
    assert all(len(pb.candidates) == 1 for pb in pbs)


# ---------- unit: vote ----------
def _pb(*contents, types=None):
    cands = [Candidate(src, c, [0, 0, 1, 1])
             for src, c in zip([REF, OTHER, "engine-3"], contents)]
    return PageBlock("b", "text", 0, [0, 0, 1, 1], candidates=cands)


def test_vote_agree():
    pb = _pb("giống nhau", "giống nhau")
    vote(pb, REF)
    assert pb.voted_content == "giống nhau"
    assert pb.vote_meta["needs_review"] is False


def test_vote_disagree_tiebreak_reference():
    pb = _pb("ban yến", "ban yên")            # ref=paddle="ban yến"
    vote(pb, REF)
    assert pb.voted_content == "ban yến"       # tie-break lấy reference
    assert pb.vote_meta["needs_review"] is True
    assert 0.0 < pb.vote_meta["agreement"] < 1.0


def test_vote_single_candidate_needs_review():
    pb = PageBlock("b", "text", 0, [0, 0, 1, 1],
                   candidates=[Candidate(OTHER, "chỉ 1 engine", [0, 0, 1, 1])])
    vote(pb, REF)
    assert pb.vote_meta["needs_review"] is True


# ---------- golden / integration (cần data) ----------
@pytest.fixture(scope="module")
def page2():
    from ocr_vote.adapters import PaddleOCRAdapter, MinerUAdapter
    pa, mi = PaddleOCRAdapter(PADDLE), MinerUAdapter(MINERU)
    pb, _ = pa.read()
    mb, _ = mi.read()
    per = filter_blocks({2: {REF: pb[2], OTHER: mb[2]}})
    blocks = align_page(2, per[2], REF)
    for b in blocks:
        vote(b, REF)
    return blocks


@needs_data
def test_golden_page2_all_matched(page2):
    # trang 2: 6 block nội dung, cả 2 engine cùng phát hiện -> đều 2-candidate
    assert len(page2) == 6
    assert all(len(b.candidates) == 2 for b in page2)


@needs_data
def test_golden_page2_chinh_bien_agrees(page2):
    b = page2[0]
    assert b.voted_content == "CHÍNH BIÊN"
    assert b.vote_meta["needs_review"] is False


@needs_data
def test_golden_page2_giap_ngo_disagree_votes_reference(page2):
    giap = next(b for b in page2 if b.voted_content.startswith("Giáp Ngọ"))
    paddle = next(c for c in giap.candidates if c.source == REF)
    assert giap.voted_content == paddle.content       # tie-break = PaddleOCR
    # PaddleOCR đọc "ban yên" (sai), MinerU "ban yến" -> phải cờ review
    assert giap.vote_meta["needs_review"] is True
