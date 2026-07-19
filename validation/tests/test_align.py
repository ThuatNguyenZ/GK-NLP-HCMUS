# -*- coding: utf-8 -*-
"""Test Stage 2 (align.py + season_anchor.py): unit, không cần data thật."""
from validation.align import align_juan, split_by_ratio
from validation.season_anchor import find_season_month, split_entries_by_group


# ---------- align_juan: gộp câu Hán-rỗng ----------
def test_align_juan_no_empty_han_and_conserves():
    # 4 ký tự Hán nhưng 6 câu Việt -> vài câu sẽ bị Hán rỗng -> phải gộp
    han_fascicle = {"juan": 1, "groups": [{"text": "甲乙丙丁"}]}
    entries = [{"id": "e0", "needs_review": False,
                "text": "Câu một. Câu hai. Câu ba. Câu bốn. Câu năm. Câu sáu."}]
    pairs = align_juan(han_fascicle, entries, "ratio-split")
    assert pairs, "phải có ít nhất 1 cặp"
    assert all(p.han_text.strip() for p in pairs), "không cặp nào được có Hán rỗng"
    # bảo toàn: nối phần Hán các cặp = text gốc
    assert "".join(p.han_text for p in pairs) == "甲乙丙丁"
    # mọi câu Việt vẫn xuất hiện đủ (gộp chứ không mất)
    joined = " ".join(p.viet_text for p in pairs)
    for c in ["Câu một", "Câu sáu"]:
        assert c in joined


# ---------- split_by_ratio ----------
def test_split_by_ratio_preserves_total_length():
    text = "一二三四五六七八九十" * 5   # 50 ký tự
    parts = split_by_ratio(text, [10, 20, 30])
    assert "".join(parts) == text
    assert len(parts) == 3


def test_split_by_ratio_single_part_noop():
    assert split_by_ratio("abc", [5]) == ["abc"]


def test_split_by_ratio_does_not_cut_inside_annotation():
    text = "前段文字〈 這是註解不能被切開 〉後段文字後段文字後段文字"
    # cắt điểm rơi ngay giữa chú giải -> phải dịch ra ngoài dấu 〉
    parts = split_by_ratio(text, [1, 100])
    assert "〈" not in parts[0] or "〉" in parts[0]
    assert "".join(parts) == text


# ---------- season_anchor ----------
def test_find_season_month_variants():
    assert find_season_month("mùa xuân, tháng giêng. Dụ rằng") == {"season": "xuân", "month": 1}
    assert find_season_month("mùa hạ, tháng tư có việc") == {"season": "hạ", "month": 4}
    assert find_season_month("mùa thu tháng 9 xảy ra") == {"season": "thu", "month": 9}
    assert find_season_month("không có mốc gì ở đây") is None


def test_split_entries_by_group_uses_season_markers_in_order():
    entries = [
        {"id": "e0", "text": "mùa xuân, tháng giêng. Việc thứ nhất."},
        {"id": "e1", "text": "Việc thứ hai, tiếp tục cùng tháng."},
        {"id": "e2", "text": "mùa hạ, tháng tư. Việc thứ ba."},
        {"id": "e3", "text": "Việc thứ tư."},
    ]
    groups = split_entries_by_group(entries, 2)
    assert [e["id"] for e in groups[0]] == ["e0", "e1"]
    assert [e["id"] for e in groups[1]] == ["e2", "e3"]


def test_split_entries_by_group_single_group_noop():
    entries = [{"id": "e0", "text": "abc"}]
    assert split_entries_by_group(entries, 1) == [entries]
