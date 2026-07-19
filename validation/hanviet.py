# -*- coding: utf-8 -*-
"""Âm Hán-Việt cho từng chữ Hán (để tạo neo dóng hàng câu Hán↔Việt).

Nguồn chính: Unihan `kVietnamese` qua package `cihai` (pip). Unihan thiếu/khác
biến thể một số chữ (vd 范 Phạm, 春 xuân bị thiếu; 樑 cho 'rường' thay 'lương'),
nên bổ sung `_FALLBACK` các chữ thường gặp và cho phép khớp MỜ (bỏ dấu thanh +
gập về ASCII) ở phía dùng (anchor.py).

Đọc-only, có cache trong-tiến-trình. Không cần mạng sau khi cihai đã bootstrap.
"""
from __future__ import annotations

import functools
import unicodedata

# Bổ sung các chữ Unihan hay thiếu / lệch biến thể trong sử liệu triều Nguyễn.
_FALLBACK = {
    "范": "phạm", "春": "xuân", "樑": "lương", "福": "phước", "沍": "hỗ",
    "黎": "lê", "陳": "trần", "阮": "nguyễn", "鄭": "trịnh", "武": "vũ",
    "命": "mệnh", "治": "trị", "德": "đức", "嗣": "tự", "紹": "thiệu",
    "隆": "long", "嘉": "gia", "定": "định", "順": "thuận", "化": "hóa",
}


@functools.lru_cache(maxsize=1)
def _cihai():
    from cihai.core import Cihai
    c = Cihai()
    if not c.unihan.is_bootstrapped:
        c.unihan.bootstrap()
    return c


@functools.lru_cache(maxsize=None)
def reading(ch: str):
    """Âm Hán-Việt (có dấu, thường) của 1 chữ, hoặc None nếu không có."""
    if ch in _FALLBACK:
        return _FALLBACK[ch]
    try:
        q = _cihai().unihan.lookup_char(ch).first()
    except Exception:
        return None
    kv = getattr(q, "kVietnamese", None) if q else None
    if not kv:
        return None
    # kVietnamese có thể liệt kê nhiều âm cách nhau bởi khoảng trắng -> lấy âm đầu.
    return kv.split()[0].strip().lower() or None


def fold(s: str) -> str:
    """Gập âm tiết về ASCII không dấu, chữ thường (đ->d) để khớp mờ.

    Bỏ dấu thanh VÀ dấu nguyên âm (â/ă/ê/ô/ơ/ư -> a/a/e/o/o/u) để dung sai biến
    thể vùng khi tạo neo. Ví dụ: 'Trương'->'truong', 'Phạm'->'pham'.
    """
    if not s:
        return ""
    s = s.replace("đ", "d").replace("Đ", "D")
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return s.lower()


def fold_reading(ch: str):
    """Âm HV đã gập ASCII của 1 chữ Hán, hoặc None."""
    r = reading(ch)
    return fold(r) if r else None
