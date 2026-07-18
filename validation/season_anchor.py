"""Stage 2 — tìm mốc mùa+tháng trong text tiếng Việt (song song `_SEASON_MONTH_RE`
của han_extract/reflow.py bên chữ Hán), dùng để chia entry Việt theo group Hán
khi 1 quyển có nhiều group (nhiều tháng).
"""
from __future__ import annotations

import re

_SEASON = "xuân|hạ|thu|đông"
_MONTH_WORD = ("mười một|mười hai|mười|giêng|một|hai|ba|tư|bốn|năm|sáu|"
               "bảy|tám|chín")
_SEASON_MONTH_RE = re.compile(
    r"mùa\s+(" + _SEASON + r")[,.\s]*tháng\s+(\d{1,2}|" + _MONTH_WORD + r")\b",
    re.IGNORECASE,
)

_MONTH_WORD_NUM = {
    "giêng": 1, "một": 1, "hai": 2, "ba": 3, "tư": 4, "bốn": 4, "năm": 5,
    "sáu": 6, "bảy": 7, "tám": 8, "chín": 9, "mười": 10,
    "mười một": 11, "mười hai": 12,
}


def _month_num(s: str):
    s = s.strip().lower()
    if s.isdigit():
        return int(s)
    return _MONTH_WORD_NUM.get(s)


def find_season_month(text: str, head: int = 100):
    """Mốc mùa+tháng ở ĐẦU text (trong `head` ký tự) -> {season, month} hoặc None."""
    m = _SEASON_MONTH_RE.search(text[:head])
    if not m:
        return None
    return {"season": m.group(1).lower(), "month": _month_num(m.group(2))}


def split_entries_by_group(entries: list, n_groups: int) -> list:
    """Chia `entries` (đã theo thứ tự) thành `n_groups` đoạn con dựa trên các entry
    mà câu đầu chứa mốc mùa+tháng (mốc ĐẦU không tính là ranh giới, giống bên Hán).
    Nếu không tìm đủ ranh giới, các nhóm cuối rỗng.
    """
    if n_groups <= 1:
        return [entries]
    boundaries = [i for i, e in enumerate(entries)
                  if i > 0 and find_season_month(e["text"]) is not None]
    cuts = boundaries[: n_groups - 1]
    groups, start = [], 0
    for c in cuts:
        groups.append(entries[start:c])
        start = c
    groups.append(entries[start:])
    while len(groups) < n_groups:
        groups.append([])
    return groups
