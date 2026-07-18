# -*- coding: utf-8 -*-
"""Test nhánh 2 (C1 extract + C2 reflow)."""
import glob
import pytest

from han_extract.reflow import (reflow, parse_opening, split_by_month, _han_year)
from han_extract.extract import load, juan_bodies, TAP_RANGE


# ---- unit ----
def test_han_year():
    assert _han_year("十五") == 15
    assert _han_year("元") == 1
    assert _han_year("二十") == 20
    assert _han_year("十一") == 11
    assert _han_year("三") == 3


def test_reflow_joins_wrapped_lines():
    assert reflow(["甲午明命十", "五年春正月"]) == "甲午明命十五年春正月"
    assert reflow([" 春正月 ", "", "朔諭"]) == "春正月朔諭"


def test_parse_opening_full():
    d = parse_opening("甲午明命十五年 〈 淸道光十四年 〉 春正月朔諭凡京官")
    assert d["lunar_year"] == "甲午"
    assert d["era"] == "明命" and d["year"] == 15
    assert d["season"] == "春" and d["month"] == 1


def test_split_ignores_duration_months():
    # '六月錢米'(6 tháng, thời lượng) & '二十七月'(27 tháng) KHÔNG phải mốc lịch
    t = "甲午明命十五年春正月朔諭六月錢米二十七月內免朝賀"
    assert len(split_by_month(t)) == 1     # chỉ 1 mốc mùa+tháng: 春正月


def test_split_two_calendar_months():
    t = "乙未明命十六年春正月朔某事夏四月甲子某事"
    g = split_by_month(t)
    assert len(g) == 2
    assert g[1]["date_han"] == "夏四月"


# ---- golden (cần file Hán) ----
_SRC = glob.glob("*full.txt")
needs_data = pytest.mark.skipif(not _SRC, reason="cần file 大南寔錄_full.txt")


@needs_data
def test_golden_tap4_range():
    lines = load(_SRC[0])
    ky, jf, jt = TAP_RANGE[4]
    bodies = juan_bodies(lines, ky, jf, jt)
    assert len(bodies) == 60           # 卷117..176
    assert 117 in bodies and 176 in bodies


@needs_data
def test_golden_juan117_opening():
    lines = load(_SRC[0])
    bodies = juan_bodies(lines, 2, 117, 117)
    d = parse_opening(reflow(bodies[117]))
    assert d["era"] == "明命" and d["year"] == 15 and d["month"] == 1
