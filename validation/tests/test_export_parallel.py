# -*- coding: utf-8 -*-
"""Test xuất output chuẩn thầy: raw.txt / parallel.tsv / parallel.xlsx."""
import io

from validation.export import (write_parallel_tsv, write_parallel_xlsx,
                                write_raw_txt)
from validation.schema import EntryPair


def _pair(pid, han, viet, juan=117, method="anchor+ratio", review=False):
    return EntryPair(juan=juan, han_text=han, viet_text=viet,
                     alignment_method=method, needs_review=review, pair_id=pid)


def test_write_parallel_tsv_three_columns(tmp_path):
    pairs = [_pair("DNTL04-0001", "甲午春正月", "Giáp Ngọ, tháng giêng."),
             _pair("DNTL04-0002", "諭凡京官", "Dụ rằng phàm quan trong Kinh.")]
    path = tmp_path / "t_parallel.tsv"
    write_parallel_tsv(pairs, str(path))
    lines = io.open(path, encoding="utf-8").read().splitlines()
    assert len(lines) == 2
    cols = lines[0].split("\t")
    assert cols == ["DNTL04-0001", "甲午春正月", "Giáp Ngọ, tháng giêng."]


def test_write_parallel_tsv_sanitizes_tab_and_newline(tmp_path):
    pairs = [_pair("P1", "漢\t字", "câu\nxuống dòng")]
    path = tmp_path / "s.tsv"
    write_parallel_tsv(pairs, str(path))
    line = io.open(path, encoding="utf-8").read().splitlines()[0]
    assert line.split("\t") == ["P1", "漢 字", "câu xuống dòng"]


def test_write_raw_txt_concatenates_content(tmp_path):
    viet_data = {"content": [
        {"id": "a", "type": "title", "text": "CHÍNH BIÊN"},
        {"id": "b", "type": "entry", "text": "Nội dung mục 1."},
        {"id": "c", "type": "entry", "text": "   "},   # rỗng -> bỏ
    ]}
    path = tmp_path / "raw.txt"
    write_raw_txt(viet_data, str(path))
    assert io.open(path, encoding="utf-8").read().splitlines() == [
        "CHÍNH BIÊN", "Nội dung mục 1."]


def test_write_parallel_xlsx_roundtrip(tmp_path):
    from openpyxl import load_workbook
    pairs = [_pair("DNTL04-0001", "漢字", "Câu Việt", review=True)]
    path = tmp_path / "p.xlsx"
    write_parallel_xlsx(pairs, str(path))
    ws = load_workbook(str(path)).active
    assert [c.value for c in ws[1]] == [
        "pair_id", "han_sentence", "viet_sentence", "juan",
        "alignment_method", "needs_review"]
    assert [c.value for c in ws[2]][:3] == ["DNTL04-0001", "漢字", "Câu Việt"]
    assert ws.freeze_panes == "A2"
