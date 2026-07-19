# -*- coding: utf-8 -*-
"""Test tách câu tiếng Việt (sentence_split.py)."""
from validation.sentence_split import split_sentences


def test_basic_split_on_terminal_then_capital():
    assert split_sentences("Vua ban chiếu. Quần thần vâng mệnh.") == [
        "Vua ban chiếu.", "Quần thần vâng mệnh."]


def test_no_punctuation_returns_single_sentence():
    assert split_sentences("Một đoạn không có dấu câu nào cả") == [
        "Một đoạn không có dấu câu nào cả"]


def test_empty_returns_empty_list():
    assert split_sentences("") == []
    assert split_sentences("   ") == []


def test_does_not_split_inside_square_brackets():
    # dấu chấm/khoảng trắng bên trong [...] không được cắt
    out = split_sentences("Năm Minh Mệnh thứ 15 [1834. Giáp Ngọ] có việc. Sau đó xong.")
    assert out == ["Năm Minh Mệnh thứ 15 [1834. Giáp Ngọ] có việc.", "Sau đó xong."]


def test_does_not_split_inside_parentheses():
    out = split_sentences("Vua dụ (Thanh Đạo Quang năm thứ 14. rồi) ban thưởng. Hết.")
    assert out == ["Vua dụ (Thanh Đạo Quang năm thứ 14. rồi) ban thưởng.", "Hết."]


def test_does_not_split_inside_han_annotation():
    out = split_sentences("Trước 〈 chú giải. còn tiếp 〉 sau. Kết thúc.")
    assert out == ["Trước 〈 chú giải. còn tiếp 〉 sau.", "Kết thúc."]


def test_does_not_split_decimal_number():
    assert split_sentences("Số 3.14 rất nhỏ. Kết thúc.") == [
        "Số 3.14 rất nhỏ.", "Kết thúc."]


def test_semicolon_is_not_a_sentence_boundary():
    # `;` trong bản dịch sử liệu = dấu liệt kê trong 1 câu, KHÔNG tách
    assert split_sentences("Việc thứ nhất ; Việc thứ hai. Vâng.") == [
        "Việc thứ nhất ; Việc thứ hai.", "Vâng."]


def test_question_and_exclamation_still_split():
    assert split_sentences("Thật ư? Vâng! Xong.") == ["Thật ư?", "Vâng!", "Xong."]


def test_absorbs_trailing_closing_quote():
    # `!".` giữ dấu đóng ở CUỐI câu trước, không sinh câu rác `".`
    assert split_sentences('Hãy cố gắng lên!". Lại dự.') == [
        'Hãy cố gắng lên!".', "Lại dự."]
    # nháy cong `”.`
    assert split_sentences("Mạnh thanh thế quân ta”. Vậy thưởng.") == [
        "Mạnh thanh thế quân ta”.", "Vậy thưởng."]


def test_opening_quote_after_terminal_still_starts_new_sentence():
    # nháy thẳng có KHOẢNG TRẮNG trước -> là MỞ câu mới, không bị hút
    assert split_sentences('Xong. "Ta biết rồi.') == ["Xong.", '"Ta biết rồi.']


def test_numbered_list_marker_not_split_off():
    # marker "1." "2." gộp vào phần văn bản theo sau, không đứng lẻ
    out = split_sentences("Bàn rằng. 1. Điều thứ nhất. 2. Điều thứ hai.")
    assert "1." not in out and "2." not in out
    assert out == ["Bàn rằng.", "1. Điều thứ nhất.", "2. Điều thứ hai."]


def test_does_not_split_after_colon_list():
    # bản dịch cổ dùng ':' để liệt kê, không phải hết câu
    out = split_sentences("Chuẩn cho các quan: gồm A và B rồi thôi.")
    assert out == ["Chuẩn cho các quan: gồm A và B rồi thôi."]
