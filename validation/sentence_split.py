# -*- coding: utf-8 -*-
"""Tách câu tiếng Việt (chỉ thư viện chuẩn) cho bản dịch sử liệu cổ.

Chữ Hán KHÔNG có dấu câu nên không tách câu Hán bằng ngôn ngữ học được; ta chỉ
tách câu phía Việt (có dấu câu) rồi cắt Hán theo tỷ lệ (xem align.py). Module này
chỉ lo phần Việt.

Quy tắc:
- Ranh giới câu = dấu cuối câu `. ! ? …` ở ĐỘ SÂU NGOẶC = 0, theo sau (bỏ qua
  khoảng trắng) là chữ HOA / chữ số / dấu mở câu, hoặc hết chuỗi.
- `;` KHÔNG phải dấu cuối câu (bản dịch sử liệu dùng `;` để LIỆT KÊ trong 1 câu).
- Hút cụm dấu ĐÓNG liền sau dấu cuối (vd `!".` `?”.` `."`) vào CUỐI câu trước để
  không sinh câu rác kiểu `".` — nháy thẳng `"`/`'` chỉ coi là đóng khi liền ngay
  sau dấu cuối (không khoảng trắng); có khoảng trắng trước thì vẫn là MỞ câu mới.
- KHÔNG cắt bên trong `[...]` (vd `[1834]`), `(...)` (vd `(Thanh Đạo Quang…)`),
  `〈...〉` (chú giải).
- KHÔNG cắt ở dấu chấm thập phân (số . số, vd `3.14`).
- KHÔNG cắt ở marker số thứ tự (`1.` `2.`) — gộp vào phần văn bản theo sau.
- KHÔNG cắt sau `:` (bản dịch cổ dùng `:` để liệt kê rất nhiều).
- Entry không có dấu câu -> trả về [text] (1 "câu").
"""
from __future__ import annotations

_OPEN = {"[": "]", "(": ")", "〈": "〉"}
_CLOSE = {"]", ")", "〉"}
_TERMINALS = set(".!?…")
# Dấu ĐÓNG cuối câu được hút vào câu trước nếu liền ngay sau dấu cuối.
_CLOSERS = set("”’»\"')]〉")
# Ký tự có thể MỞ ĐẦU một câu mới (ngoài chữ hoa / chữ số).
_START = set("\"“«‘'([")


def split_sentences(text: str) -> list:
    """Tách `text` thành danh sách câu tiếng Việt đã strip (bỏ câu rỗng)."""
    text = (text or "").strip()
    if not text:
        return []

    n = len(text)
    depth = 0
    sentences = []
    start = 0
    i = 0
    while i < n:
        ch = text[i]
        if ch in _OPEN:
            depth += 1
            i += 1
            continue
        if ch in _CLOSE:
            if depth > 0:
                depth -= 1
            i += 1
            continue
        if ch in _TERMINALS and depth == 0:
            # gộp cụm dấu liên tiếp ("...", "?!", "…")
            j = i
            while j + 1 < n and text[j + 1] in _TERMINALS:
                j += 1

            # dấu chấm thập phân: số . số -> không phải ranh giới
            if ch == "." and i > 0 and text[i - 1].isdigit():
                k = j + 1
                while k < n and text[k] == " ":
                    k += 1
                if k < n and text[k].isdigit():
                    i = j + 1
                    continue

            # marker số thứ tự ("1." "2."): đoạn đang chờ toàn chữ số -> gộp, không cắt
            if ch == "." and text[start:i].strip().isdigit():
                i = j + 1
                continue

            # hút các dấu ĐÓNG liền kề (không khoảng trắng): !".  ?”.  ."
            while j + 1 < n and text[j + 1] in _CLOSERS:
                j += 1

            # nhìn tiếp: bỏ qua khoảng trắng
            k = j + 1
            while k < n and text[k] in " \t":
                k += 1
            if k >= n:
                boundary = True
            else:
                nxt = text[k]
                boundary = nxt.isupper() or nxt.isdigit() or nxt in _START

            if boundary:
                seg = text[start:j + 1].strip()
                if seg:
                    sentences.append(seg)
                start = k
                i = k
                continue
            i = j + 1
            continue
        i += 1

    tail = text[start:].strip()
    if tail:
        sentences.append(tail)
    return sentences
