"""B4 — enrich: fascicle (quyển), date_marker, page_type.

Chạy trên voted_content của dữ liệu voting (dạng dict trang từ JSONL).
Heuristic, có thể sai -> tách riêng, không đụng dữ liệu vote.
"""
from __future__ import annotations

import re

# --- Roman numeral ---
_ROMAN = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"),
          (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"),
          (5, "V"), (4, "IV"), (1, "I")]
_RVAL = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}


def roman_to_int(s: str):
    s = s.upper()
    if not s or any(c not in _RVAL for c in s):
        return None
    total, prev = 0, 0
    for c in reversed(s):
        v = _RVAL[c]
        total += -v if v < prev else v
        prev = max(prev, v)
    return total


# --- Fascicle (quyển) ---
# Marker dạng "ĐỀ NHỊ KỶ - QUYỂN CXVII" (OCR: QUYỂN/QUYẾN/QUYỀN...) + số La Mã.
# `\b(?!\s*\d)`: số La Mã là 1 từ trọn, KHÔNG theo sau bởi số trang -> loại
# dòng MỤC LỤC kiểu "Quyển CLXV 851".
_FASC_RE = re.compile(r"QUY.N\s+([IVXLCDM]{1,12})\b(?!\s*\d)")


def detect_fascicle(blocks):
    """Tìm số quyển trong các block của 1 trang -> int, hoặc None."""
    for b in blocks:
        txt = (b.get("voted_content") or "").upper()
        m = _FASC_RE.search(txt)
        if m:
            n = roman_to_int(m.group(1))
            if n:
                return n
    return None


# --- Date marker ---
_ERAS = "Minh Mệnh|Thiệu Trị|Gia Long|Tự Đức|Kiến Phúc|Hàm Nghi|Đồng Khánh"
_DATE_RE = re.compile(
    r"năm\s+(" + _ERAS + r")\s+thứ\s+(\d+)\s*\[(\d{4})\]")


def extract_date(text: str, head: int = 45):
    """Chỉ lấy date MỞ ĐẦU mục (trong `head` ký tự đầu) để tránh date tham chiếu
    giữa đoạn (vd 'từ năm Minh Mệnh thứ 14 [1833] trở về trước')."""
    m = _DATE_RE.search(text or "")
    if not m or m.start() > head:
        return None
    return {"era": m.group(1), "year": int(m.group(2)),
            "western": int(m.group(3))}


# --- Kỷ (紀) ---
_KY_ORD = {"NHẤT": 1, "NHỊ": 2, "TAM": 3, "TỨ": 4, "TƯ": 4,
           "NGŨ": 5, "LỤC": 6, "THẤT": 7}
_KY_RE = re.compile(r"Đ[ỀỆ]\s+(" + "|".join(_KY_ORD) + r")\s+KỶ")


def detect_ky(text: str):
    """'ĐỀ NHỊ KỶ' -> 2 (第二紀). None nếu không thấy."""
    m = _KY_RE.search((text or "").upper())
    return _KY_ORD[m.group(1)] if m else None


# --- Nhận diện heading quyển & dòng mục lục ---
def is_fascicle_header(text: str) -> bool:
    """Dòng cấu trúc: 'ĐỀ ... KỶ - QUYỂN <La Mã>' hoặc 'THỰC LỤC VỀ ...' (tên kỷ)."""
    up = (text or "").upper()
    return bool(_FASC_RE.search(up)) or "THỰC LỤC VỀ" in up


def is_toc_line(text: str) -> bool:
    """Dòng MỤC LỤC: 'Quyển <La Mã> <số trang>' (số La Mã theo sau bởi số)."""
    return bool(re.search(r"QUY.N\s+[IVXLCDM]+\s+\d", (text or "").upper()))


# --- Page type ---
def classify_page_type(blocks, fascicle) -> str:
    if not any(b.get("type") in ("text", "title", "subtitle") for b in blocks):
        return "blank"
    has_paragraph = any(len(b.get("voted_content") or "") >= 200
                        for b in blocks if b.get("type") == "text")
    if fascicle is None:
        # trước quyển đầu: có đoạn dài = front matter (上諭/表/凡例... -> GIỮ);
        # chỉ toàn block ngắn = bìa/tên sách (-> bỏ).
        return "front_matter" if has_paragraph else "cover"
    return "content"
