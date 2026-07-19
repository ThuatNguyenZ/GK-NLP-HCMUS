# -*- coding: utf-8 -*-
"""Test tạo neo + nội suy (anchor.py) và chuẩn hóa âm (hanviet.fold)."""
import pytest

from validation.anchor import (_lis_by_viet, _number_candidates, _parse_han_numbers,
                               _parse_han_run, find_anchors, map_viet_to_han)
from validation.hanviet import fold


# ---------- parser số Hán (thuần) ----------
def test_parse_han_run_values():
    assert _parse_han_run("十五") == 15
    assert _parse_han_run("二十七") == 27
    assert _parse_han_run("九十九") == 99
    assert _parse_han_run("三百") == 300
    assert _parse_han_run("一千二百") == 1200
    assert _parse_han_run("四百七十") == 470


def test_lang_char_not_a_numeral():
    # 兩 là đơn vị 'lạng', không phải số 2 -> 三十兩 chỉ ra số 30
    assert _parse_han_numbers("賞三十兩") == [(1, 30)]


def test_number_candidates_matches_equal_values():
    han = "慶和十一站凡三十六站"          # 11 ... 36
    viet = "Khánh Hòa 11 trạm, cộng 36 trạm"
    cands = _number_candidates(han, viet, 10)
    # phải có neo cho 11 (vị trí 十 = index 2) và 36 (三 = index 6)
    hpos = {h for h, _ in cands}
    assert han.index("十") in hpos
    assert han.index("三") in hpos


def test_number_anchors_help_where_no_names():
    han = "承天六站廣南七站慶和十一站平順十六站凡三十六站"
    viet = ("Thừa Thiên 6 trạm, Quảng Nam 7 trạm, Khánh Hòa 11 trạm, "
            "Bình Thuận 16 trạm, cộng 36 trạm")
    anchors = find_anchors(han, viet)   # không có tên riêng -> chỉ neo số
    assert anchors, "neo theo số phải tạo được mốc ở đoạn hành chính"


# ---------- fold (thuần, không cần cihai) ----------
def test_fold_strips_tones_and_diacritics():
    assert fold("Trương") == "truong"
    assert fold("Phạm") == "pham"
    assert fold("Đức") == "duc"
    assert fold("Giảng") == "giang"


# ---------- map_viet_to_han (nội suy tuyến tính từng khúc) ----------
def test_map_endpoints():
    assert map_viet_to_han([], 100, 200, 0) == 0
    assert map_viet_to_han([], 100, 200, 200) == 100


def test_map_linear_without_anchors():
    # không neo -> tỷ lệ thuần: vp=100/200 -> 50/100
    assert map_viet_to_han([], 100, 200, 100) == 50


def test_map_uses_anchor_as_fixed_point():
    anchors = [(10, 50)]     # ký tự Việt 50 <-> ký tự Hán 10
    assert map_viet_to_han(anchors, 100, 200, 50) == 10
    # trước neo: (0,0)->(10,50), vp=25 -> 5
    assert map_viet_to_han(anchors, 100, 200, 25) == 5


# ---------- LIS loại neo chéo ----------
def test_lis_drops_crossing_anchors():
    # (1,10) chéo: chuỗi tăng dài nhất là (0,0),(2,3),(3,4) -> bỏ (1,10)
    chain = _lis_by_viet([(0, 0), (1, 10), (2, 3), (3, 4)])
    viets = [v for _, v in chain]
    assert viets == sorted(viets)          # đơn điệu tăng theo viet_idx
    assert len(chain) == 3
    assert (1, 10) not in chain


# ---------- neo thật qua âm Hán-Việt (cần cihai) ----------
try:
    from validation.hanviet import reading
    _HAS_CIHAI = reading("張") is not None
except Exception:
    _HAS_CIHAI = False

needs_cihai = pytest.mark.skipif(not _HAS_CIHAI, reason="cần cihai + Unihan đã bootstrap")


@needs_cihai
def test_find_anchors_matches_transliterated_name():
    from validation.anchor import find_anchors
    han = "參贊張明講等"                        # ...Trương Minh Giảng...
    viet = "Bọn Tham tán Trương Minh Giảng đánh giặc"
    anchors = find_anchors(han, viet)
    assert anchors, "phải tìm được ít nhất 1 neo cho Trương Minh Giảng"
    # neo trỏ vào vị trí 張 (index 2) bên Hán
    assert any(h == han.index("張") for h, _ in anchors)
