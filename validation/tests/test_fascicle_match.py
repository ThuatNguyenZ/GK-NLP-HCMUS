# -*- coding: utf-8 -*-
"""Test Stage 1 (fascicle_match.py): unit (không cần data) + golden (cần data thật)."""
import json
import os

import pytest

from validation.fascicle_match import (_header_anchors, _fascicle_blocks,
                                        _split_entries_by_ratio, match_fascicles)

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HAN4 = os.path.join(ROOT, "optimized_output", "han", "han_vol4.json")
VIET4 = os.path.join(ROOT, "optimized_output", "final", "content_vol4.json")
has_data = os.path.isfile(HAN4) and os.path.isfile(VIET4)
needs_data = pytest.mark.skipif(not has_data, reason="cần optimized_output/han + final thật")


def _entry(id_, fascicle, text, type_="entry"):
    return {"id": id_, "type": type_, "fascicle": fascicle, "text": text}


# ---------- unit: lọc header giả ----------
def test_header_anchors_rejects_toc_line():
    content = [
        _entry("q1_toc", 1, "- Quyển V (1842) ..... 277\n- Quyển VI ..... 295",
               type_="fascicle_header"),
        _entry("q5_hdr", 5, "ĐỀ TAM KỶ - QUYỀN V", type_="fascicle_header"),
    ]
    anchors = _header_anchors(content, 1, 10)
    assert [v for _, v in anchors] == [5]


def test_header_anchors_rejects_non_monotonic():
    content = [
        _entry("a", 30, "ĐỀ TAM KỶ - QUYỀN XXX", type_="fascicle_header"),
        _entry("b", 22, "ĐỀ TAM KỶ - QUYỀN XXII", type_="fascicle_header"),  # OCR lùi số -> loại
    ]
    anchors = _header_anchors(content, 1, 72)
    assert [v for _, v in anchors] == [30]


# ---------- unit: cắt khối theo fascicle ----------
def test_fascicle_blocks_groups_by_value():
    content = [
        _entry("a1", 1, "x", type_="title"),
        _entry("a2", 1, "văn bản 1"),
        _entry("a3", 1, "văn bản 2"),
        _entry("b1", 2, "văn bản 3"),
        _entry("front", None, "bỏ qua"),
    ]
    blocks = _fascicle_blocks(content)
    assert [val for _, _, val, _ in blocks] == [1, 2]
    assert len(blocks[0][3]) == 2   # 2 entry (bỏ title)
    assert len(blocks[1][3]) == 1


# ---------- unit: chia theo tỷ lệ độ dài ----------
def test_split_entries_by_ratio_matches_length_proportion():
    entries = [_entry(f"e{i}", 1, "x" * 10) for i in range(6)]   # 6 entry, đều dài 10
    han_lens = [100, 100, 200]     # juan giữa nặng gấp đôi 2 juan đầu/cuối
    groups = _split_entries_by_ratio(entries, 3, han_lens)
    assert sum(len(g) for g in groups) == 6
    assert len(groups) == 3
    # juan giữa (tỷ lệ 200/400=0.5) nên chứa nhiều entry hơn 2 juan còn lại cộng lại không quá lệch
    assert len(groups[1]) >= len(groups[0])


def test_split_entries_by_ratio_single_juan_noop():
    entries = [_entry("e0", 1, "abc")]
    assert _split_entries_by_ratio(entries, 1, [50]) == [entries]


# ---------- golden (cần data thật) ----------
@needs_data
def test_golden_juan117_matches_measured_stats():
    han = json.load(open(HAN4, encoding="utf-8"))
    viet = json.load(open(VIET4, encoding="utf-8"))
    matches = match_fascicles(viet["content"], han["fascicles"], 117, 176)
    m117 = next(m for m in matches if m.juan == 117)
    assert len(m117.entry_ids) == 97
    assert m117.han_chars == 10833


@needs_data
def test_golden_all_juan_matched_both_volumes():
    for vol, (jfrom, jto) in ((4, (117, 176)), (5, (177, 220))):
        han = json.load(open(os.path.join(ROOT, "optimized_output", "han",
                                           f"han_vol{vol}.json"), encoding="utf-8"))
        viet = json.load(open(os.path.join(ROOT, "optimized_output", "final",
                                            f"content_vol{vol}.json"), encoding="utf-8"))
        matches = match_fascicles(viet["content"], han["fascicles"], jfrom, jto)
        assert len(matches) == len(han["fascicles"])
