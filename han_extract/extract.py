"""C1 — extract các quyển 卷 của 1 tập từ 大南寔錄_full.txt.

Bỏ front matter (上諭/表/凡例/總目/職名), 列傳, và các kỷ 紀 khác.
"""
from __future__ import annotations

import glob
import io
import os
import re

# Section 紀 (kỷ) trong 正編. Khớp CHÍNH XÁC để không dính '第六紀附編'.
KY_SECTION = {
    1: "## 大南寔錄正編第一紀",
    2: "## 大南寔錄正編第二紀",
    3: "## 大南寔錄正編第三紀",
    4: "## 大南寔錄正編第四紀",
    5: "## 大南寔錄正編第五紀",
    6: "## 大南寔錄正編第六紀",
    7: "## 大南寔錄正編第七紀",
}

# Tập (bản Việt) -> (kỷ, 卷 đầu, 卷 cuối). Xác minh từ file Hán.
TAP_RANGE = {
    4: (2, 117, 176),
    5: (2, 177, 220),
    6: (3, 1, 72),
}

_JUAN_RE = re.compile(r"# 卷(\d+)$")


def load(path: str) -> list:
    # Tên file có dấu tiếng Việt hay lệch chuẩn hoá Unicode (NFC/NFD) -> glob theo đuôi.
    if not os.path.exists(path):
        cand = (glob.glob(path) or glob.glob("*full.txt")
                or glob.glob(os.path.join(os.path.dirname(path) or ".", "*full.txt")))
        if cand:
            path = cand[0]
    return io.open(path, encoding="utf-8").read().split("\n")


def _ky_range(lines: list, ky: int):
    head = KY_SECTION[ky]
    start = next(i for i, l in enumerate(lines) if l.strip() == head)
    end = next((i for i in range(start + 1, len(lines))
                if lines[i].strip().startswith("## ")), len(lines))
    return start, end


def juan_bodies(lines: list, ky: int, jfrom: int, jto: int) -> dict:
    """{juan_no -> [body lines]} cho các 卷 trong [jfrom, jto] của kỷ `ky`."""
    start, end = _ky_range(lines, ky)
    hdrs = [(i, int(m.group(1)))
            for i in range(start, end)
            for m in [_JUAN_RE.match(lines[i].strip())] if m]
    out = {}
    for k, (i, jn) in enumerate(hdrs):
        if not (jfrom <= jn <= jto):
            continue
        nxt = hdrs[k + 1][0] if k + 1 < len(hdrs) else end
        out[jn] = [lines[j] for j in range(i + 1, nxt)]
    return out
