# -*- coding: utf-8 -*-
"""Test benchmark_sugia.py (unit thuần, không cần PDF thật)."""
from validation.benchmark_sugia import (boundary_fractions, compare_boundaries,
                                          han_integrity, split_paragraphs)
from validation.schema import EntryPair


def test_boundary_fractions_basic():
    # 3 đoạn dài 10/20/30 -> ranh giới tích lũy 10/60, 30/60 (bỏ ranh giới cuối)
    assert boundary_fractions([10, 20, 30]) == [10 / 60, 30 / 60]


def test_boundary_fractions_empty_or_single():
    assert boundary_fractions([]) == []
    assert boundary_fractions([5]) == []


def test_compare_boundaries_perfect_match():
    truth = [0.1, 0.3, 0.5, 0.7, 0.9]
    result = compare_boundaries(list(truth), truth)
    assert result["pct_within_tol"] == 1.0
    assert result["mean_abs_error"] == 0.0


def test_compare_boundaries_uses_rank_not_nearest():
    # `ours` có 2 điểm, đều nằm sát điểm ĐẦU của `truth` (dày đặc ở đầu).
    # So "gần nhất trong toàn bộ truth" sẽ luôn khớp (sai ~0) dù thứ hạng sai lệch
    # hoàn toàn -> không phân biệt được tốt/xấu. So theo thứ hạng phải phát hiện
    # ra ours[1] (rank cuối, scale tới cuối truth) lệch xa so với vị trí thật 0.02.
    truth = [0.01, 0.02, 0.98, 0.99]
    ours = [0.015, 0.018]
    result = compare_boundaries(ours, truth)
    # rank 0 -> truth[0]=0.01 (khớp gần), rank 1 -> truth[3]=0.99 (lệch xa)
    assert result["pct_within_tol"] == 0.5


def test_split_paragraphs_drops_leading_short_headings():
    text = "Chính biên\n\nQuyển i\n\n" + ("x" * 50) + "\n\n" + ("y" * 60)
    paras = split_paragraphs(text)
    assert paras == ["x" * 50, "y" * 60]


def test_split_paragraphs_empty_text():
    assert split_paragraphs("") == []


def _pair(han_text):
    return EntryPair(juan=1, han_text=han_text, viet_text="v",
                      alignment_method="ratio-only", needs_review=False)


def test_han_integrity_ok_when_lengths_match():
    han_fascicle = {"groups": [{"text": "abc"}, {"text": "de"}]}
    pairs = [_pair("ab"), _pair("c"), _pair("de")]
    result = han_integrity(pairs, han_fascicle)
    assert result == {"han_chars_expected": 5, "han_chars_actual": 5,
                       "han_chars_match": True}


def test_han_integrity_detects_lost_chars():
    han_fascicle = {"groups": [{"text": "abcde"}, {"text": "fg"}]}
    pairs = [_pair("abc")]  # thiếu cả group "fg" -> mất chữ
    result = han_integrity(pairs, han_fascicle)
    assert result["han_chars_expected"] == 7
    assert result["han_chars_actual"] == 3
    assert result["han_chars_match"] is False
