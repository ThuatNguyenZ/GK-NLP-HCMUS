"""C2 — reflow (nối dòng ngắt-cột) + tách theo mốc niên đại (季+月).

Chữ Hán trong file ngắt dòng theo cột ~11 chữ; nối lại thành text liên tục.
Mốc lịch THẬT có tiền tố mùa (春正月) — phân biệt với 'X月' là thời lượng.
"""
from __future__ import annotations

import re

_ERAS = "明命|紹治|嗣德|建福|咸宜|同慶|成泰|維新|啓定|保大"
_CAN = "甲乙丙丁戊己庚辛壬癸"
_CHI = "子丑寅卯辰巳午未申酉戌亥"
_MONTH = r"(正月|十一月|十二月|十月|[一二三四五六七八九]月)"

_ERA_RE = re.compile(
    r"([" + _CAN + r"][" + _CHI + r"])?(" + _ERAS + r")([元一二三四五六七八九十]+)年")
# mốc lịch: mùa + (nhuận)? + tháng   -> loại 'X月' thời lượng (không có mùa)
_SEASON_MONTH_RE = re.compile(r"([春夏秋冬])(閏)?" + _MONTH)

_HAN_DIGIT = {"元": 1, "一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
              "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
_MONTH_NUM = {"正月": 1, "二月": 2, "三月": 3, "四月": 4, "五月": 5, "六月": 6,
              "七月": 7, "八月": 8, "九月": 9, "十月": 10,
              "十一月": 11, "十二月": 12}


def _han_year(s: str):
    if "十" in s:
        a, _, b = s.partition("十")
        return (_HAN_DIGIT.get(a, 1) if a else 1) * 10 + (_HAN_DIGIT.get(b, 0) if b else 0)
    return _HAN_DIGIT.get(s)


def _is_junk(s: str) -> bool:
    """Dòng KHÔNG phải nội dung: footer quyển, rác Wikisource, chú thích '↑'."""
    return (s.startswith("大南寔錄")            # footer '...卷之XXX 〈 止 〉' / tiêu đề section
            or s.startswith("↑")                # footnote Wikisource
            or "姊妹计划" in s                   # rác Wikisource (Giản thể)
            or "数据项" in s or "数据項" in s)


def reflow(body_lines) -> str:
    """Nối các dòng ngắt-cột thành 1 chuỗi Hán liên tục (đã bỏ footer + rác)."""
    return "".join(s for l in body_lines
                   for s in [l.strip()] if s and not _is_junk(s))


def parse_opening(text: str):
    """Niên đại mở đầu quyển: {lunar_year, era, year, season, month, leap}."""
    d = {}
    m = _ERA_RE.search(text[:40])
    if m:
        if m.group(1):
            d["lunar_year"] = m.group(1)
        d["era"] = m.group(2)
        d["year"] = _han_year(m.group(3))
    m = _SEASON_MONTH_RE.search(text[:60])
    if m:
        d["season"] = m.group(1)
        d["month"] = _MONTH_NUM.get(m.group(3))
        if m.group(2):
            d["leap"] = True
    return d or None


def split_by_month(text: str) -> list:
    """Tách quyển thành nhóm theo mốc mùa+tháng (mốc ĐẦU không tính là ranh giới)."""
    marks = [m.start() for m in _SEASON_MONTH_RE.finditer(text)]
    bounds = sorted(set([0] + marks[1:] + [len(text)]))
    groups = []
    for a, b in zip(bounds, bounds[1:]):
        seg = text[a:b].strip()
        if not seg:
            continue
        m = _SEASON_MONTH_RE.search(seg[:12])
        groups.append({"date_han": m.group(0) if m else None, "text": seg})
    return groups
