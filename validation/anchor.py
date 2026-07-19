# -*- coding: utf-8 -*-
"""Tạo NEO dóng hàng Hán↔Việt bằng âm Hán-Việt của tên riêng/cụm từ.

Ý tưởng: chữ Hán không có dấu câu nên cắt theo tỷ lệ bị "trôi" (tỷ lệ Hán:Việt
dao động mạnh). Nhưng tên riêng/cụm từ phiên âm Hán-Việt xuất hiện Ở CẢ HAI PHÍA
(vd 張明講 ↔ "Trương Minh Giảng"). Dò các cụm ≥2 âm khớp mờ làm ĐIỂM NEO cố định,
rồi nội suy tuyến tính từng-khúc giữa các neo -> chặn trôi.

`find_anchors` trả list `(han_char_idx, viet_char_idx)` tăng dần cả 2 chiều.
`map_viet_to_han` nội suy 1 vị trí Việt -> vị trí Hán theo các neo.
"""
from __future__ import annotations

import re

from .hanviet import fold, fold_reading

_VIET_SYL_RE = re.compile(r"[0-9A-Za-zÀ-Ỹà-ỹ]+")


def _viet_syllables(text: str):
    """List (char_idx, folded) cho từng âm tiết/từ tiếng Việt."""
    return [(m.start(), fold(m.group(0))) for m in _VIET_SYL_RE.finditer(text)]


def _han_readings(text: str):
    """List (char_idx, folded_reading) cho từng chữ Hán CÓ âm (bỏ chữ không tra được)."""
    out = []
    for i, ch in enumerate(text):
        fr = fold_reading(ch)
        if fr:
            out.append((i, fr))
    return out


def _lis_by_viet(cands):
    """Từ các cặp neo ứng viên (han_idx, viet_idx) đã sort theo han_idx, giữ chuỗi
    con dài nhất TĂNG theo viet_idx (loại neo chéo/mâu thuẫn). O(n log n)."""
    import bisect
    if not cands:
        return []
    tails = []        # viet_idx nhỏ nhất kết thúc 1 LIS độ dài k+1
    tails_idx = []    # chỉ số cand tương ứng
    prev = [-1] * len(cands)
    for k, (_, vj) in enumerate(cands):
        pos = bisect.bisect_left(tails, vj)
        if pos == len(tails):
            tails.append(vj)
            tails_idx.append(k)
        else:
            tails[pos] = vj
            tails_idx[pos] = k
        prev[k] = tails_idx[pos - 1] if pos > 0 else -1
    # dựng lại
    chain = []
    k = tails_idx[-1]
    while k != -1:
        chain.append(cands[k])
        k = prev[k]
    chain.reverse()
    return chain


# ---------- neo theo TÊN RIÊNG (âm Hán-Việt) ----------
def _name_candidates(han_text: str, viet_text: str, min_run: int) -> list:
    """Ứng viên neo: cụm ≥`min_run` âm Hán-Việt liên tiếp khớp mờ chuỗi âm Việt."""
    H = _han_readings(han_text)          # [(han_idx, fr)]
    V = _viet_syllables(viet_text)       # [(viet_idx, fv)]
    if len(H) < min_run or len(V) < min_run:
        return []

    from collections import defaultdict
    vpos = defaultdict(list)
    for vk, (_, fv) in enumerate(V):
        vpos[fv].append(vk)

    cands = []
    hk = 0
    while hk < len(H) - min_run + 1:
        fr0 = H[hk][1]
        for vk in vpos.get(fr0, ()):
            run = 1
            while (hk + run < len(H) and vk + run < len(V)
                   and H[hk + run][1] == V[vk + run][1]):
                run += 1
            if run >= min_run:
                cands.append((H[hk][0], V[vk][0]))
                break
        hk += 1
    return cands


# ---------- neo theo CON SỐ (Hán 十百千… ↔ số Ả Rập Việt) ----------
# Không đưa 兩 (đơn vị "lạng"), 元 (năm đầu) vào — dễ nhầm với danh/đơn vị.
_HAN_NUM = {"〇": 0, "零": 0, "一": 1, "二": 2, "三": 3, "四": 4,
            "五": 5, "六": 6, "七": 7, "八": 8, "九": 9,
            "十": 10, "廿": 20, "卄": 20, "卅": 30, "百": 100, "千": 1000}
_VIET_NUM_RE = re.compile(r"\d[\d.]*")


def _parse_han_run(run: str) -> int:
    """Parse 1 cụm chữ số Hán cổ -> giá trị (二十七->27, 九十九->99, 一千二百->1200)."""
    total, current = 0, 0
    for ch in run:
        v = _HAN_NUM[ch]
        if v >= 10:                       # bội số 十/百/千 (廿/卅 tính như 20/30)
            total += (current or 1) * v if v in (10, 100, 1000) else v
            current = 0
        else:
            current = current * 10 + v
    return total + current


def _parse_han_numbers(text: str) -> list:
    """List (start_idx, value) cho từng cụm chữ số Hán liên tiếp."""
    out, i, n = [], 0, len(text)
    while i < n:
        if text[i] in _HAN_NUM:
            j = i
            while j < n and text[j] in _HAN_NUM:
                j += 1
            try:
                out.append((i, _parse_han_run(text[i:j])))
            except Exception:
                pass
            i = j
        else:
            i += 1
    return out


def _parse_viet_numbers(text: str) -> list:
    """List (start_idx, value) cho số Ả Rập tiếng Việt (bỏ dấu chấm ngăn nghìn)."""
    out = []
    for m in _VIET_NUM_RE.finditer(text):
        digits = m.group(0).replace(".", "")
        if digits:
            out.append((m.start(), int(digits)))
    return out


def _number_candidates(han_text: str, viet_text: str, min_value: int) -> list:
    """Ứng viên neo theo con số: mỗi số Hán (>=`min_value`) ghép với số Việt CÙNG
    GIÁ TRỊ có vị trí tương đối gần nhất (giảm nhiễu; LIS lọc tiếp mâu thuẫn)."""
    from collections import defaultdict
    hn = [(h, v) for h, v in _parse_han_numbers(han_text) if v >= min_value]
    if not hn:
        return []
    vn_by_val = defaultdict(list)
    for vp, v in _parse_viet_numbers(viet_text):
        vn_by_val[v].append(vp)
    hlen = max(len(han_text), 1)
    vlen = max(len(viet_text), 1)
    cands = []
    for h, v in hn:
        opts = vn_by_val.get(v)
        if not opts:
            continue
        target = h / hlen
        vp = min(opts, key=lambda p: abs(p / vlen - target))
        cands.append((h, vp))
    return cands


def find_anchors(han_text: str, viet_text: str, min_run: int = 2,
                 min_number: int = 10) -> list:
    """Dò neo Hán↔Việt bằng TÊN RIÊNG (âm Hán-Việt) + CON SỐ, lọc neo chéo bằng LIS.
    Trả list `(han_char_idx, viet_char_idx)` tăng dần cả 2 chiều."""
    cands = _name_candidates(han_text, viet_text, min_run)
    cands += _number_candidates(han_text, viet_text, min_number)
    cands = sorted(set(cands))
    return _lis_by_viet(cands)


def map_viet_to_han(anchors: list, han_len: int, viet_len: int, vp: int) -> int:
    """Nội suy tuyến tính từng-khúc: vị trí ký tự Việt `vp` -> vị trí ký tự Hán.

    Dùng (0,0) và (han_len, viet_len) làm 2 mốc biên bao ngoài các neo.
    """
    pts = [(0, 0)] + [(h, v) for (h, v) in anchors] + [(han_len, viet_len)]
    # tìm khúc chứa vp theo trục Việt
    for (h1, v1), (h2, v2) in zip(pts, pts[1:]):
        if vp <= v2:
            if v2 == v1:
                return h1
            frac = (vp - v1) / (v2 - v1)
            return round(h1 + frac * (h2 - h1))
    return han_len
