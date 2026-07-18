# -*- coding: utf-8 -*-
"""Test B4/B5: roman, fascicle detection, date, page_type, finalize (gộp qua trang)."""
from ocr_vote.enrich import (roman_to_int, detect_fascicle, extract_date,
                             classify_page_type, is_fascicle_header, is_toc_line)
from ocr_vote.content import finalize, _continues


def blk(t, content, order=0, review=False):
    return {"type": t, "voted_content": content, "order": order,
            "vote_meta": {"needs_review": review}}


# ---- roman ----
def test_roman():
    assert roman_to_int("CXVII") == 117
    assert roman_to_int("CLXXV") == 175
    assert roman_to_int("XYZ") is None


# ---- fascicle detection ----
def test_detect_fascicle_heading():
    assert detect_fascicle([blk("text", "ĐỀ NHỊ KỶ - QUYỀN CXVII")]) == 117


def test_detect_fascicle_ignores_toc_with_pagenum():
    # dòng mục lục: có số trang sau số La Mã -> KHÔNG nhận
    assert detect_fascicle([blk("text", "- Chính biên Đệ nhị kỷ - Quyển CLXV 851")]) is None


def test_detect_fascicle_ignores_quyen_power_word():
    # 'quyền' (quyền lực) trong body, không có số La Mã hợp lệ theo sau
    assert detect_fascicle([blk("text", "giao cho hắn nắm quyền trong tỉnh")]) is None


# ---- date ----
def test_extract_date():
    dm = extract_date("Giáp Ngọ, năm Minh Mệnh thứ 15 [1834], mùa xuân")
    assert dm == {"era": "Minh Mệnh", "year": 15, "western": 1834}


def test_extract_date_none():
    assert extract_date("không có niên đại ở đây") is None


def test_extract_date_ignores_midparagraph_reference():
    # date nằm sâu trong đoạn (tham chiếu) -> KHÔNG lấy
    t = ("Chuẩn cho các quan to nhỏ trong Kinh và ngoài các tỉnh : "
         "từ năm Minh Mệnh thứ 14 [1833] trở về trước")
    assert extract_date(t) is None


# ---- header / TOC ----
def test_is_fascicle_header():
    assert is_fascicle_header("ĐỀ NHỊ KỶ - QUYỀN CXVII") is True
    assert is_fascicle_header("THỰC LỤC VỀ THÁNH TỔ NHÂN HOÀNG ĐẾ") is True
    assert is_fascicle_header("Giáp Ngọ, năm Minh Mệnh...") is False


def test_is_toc_line():
    assert is_toc_line("- Chính biên Đệ nhị kỷ - Quyển CLXV 851") is True
    assert is_toc_line("ĐỀ NHỊ KỶ - QUYỀN CXVII") is False


def test_page_type_frontmatter():
    # trước quyển nhưng có đoạn dài -> front_matter (giữ), không phải cover
    long_para = {"type": "text", "voted_content": "x" * 250, "order": 0,
                 "vote_meta": {"needs_review": False}}
    assert classify_page_type([long_para], None) == "front_matter"


# ---- page_type ----
def test_page_type():
    assert classify_page_type([], None) == "blank"
    assert classify_page_type([blk("text", "x")], None) == "cover"
    assert classify_page_type([blk("text", "x")], 117) == "content"


# ---- continuation ----
def test_continues():
    assert _continues("... Thái Nguyên 1 trạm,") is True
    assert _continues("Việc này ghi làm lệ lâu dài.") is False


# ---- finalize (gộp qua trang + bỏ bìa + fascicle) ----
def _page(idx, blocks):
    return {"page_index": idx, "blocks": blocks}


def test_finalize_merges_crosspage_and_drops_cover():
    pages = [
        _page(0, [blk("title", "ĐẠI NAM THỰC LỤC")]),            # cover -> bỏ
        _page(2, [blk("text", "ĐỀ NHỊ KỶ - QUYỀN CXVII", 0),
                  blk("text", "Thường tiền ... Thái Nguyên 1 trạm,", 1)]),
        _page(3, [blk("text", "Lạng Sơn 3 trạm ... cũng thế).", 0)]),
    ]
    out = finalize(pages, 4, {"sources": ["a"], "vote_method": "char-majority"})
    c = out["content"]
    # trang bìa bị bỏ -> không có "ĐẠI NAM THỰC LỤC"
    assert all("ĐẠI NAM THỰC LỤC" not in u["text"] for u in c)
    # fascicle = 117 cho mọi unit
    assert all(u["fascicle"] == 117 for u in c)
    # mục "Thường tiền..." nối với "Lạng Sơn..." thành 1 (pages [2,3])
    merged = [u for u in c if u["text"].startswith("Thường tiền")][0]
    assert merged["provenance"]["pages"] == [2, 3]
    assert "cũng thế)." in merged["text"]
    assert out["metadata"]["fascicle_range"] == [117, 117]
