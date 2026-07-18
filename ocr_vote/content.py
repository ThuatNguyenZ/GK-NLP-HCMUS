"""B5 — tạo OUTPUT CUỐI content-only từ dữ liệu voting.

- Bỏ trang bìa/trống; bỏ artifact pipeline (bbox, candidates, vote_meta...).
- Gộp mục bị cắt NGANG TRANG thành 1 đơn vị.
- Danh sách phẳng theo thứ tự đọc; giữ fascicle/date_marker/needs_review + provenance.
"""
from __future__ import annotations

import statistics

import re

from .enrich import (detect_fascicle, extract_date, classify_page_type,
                     is_fascicle_header, is_toc_line, detect_ky)

_TERMINAL = set(".!?…。”\"'》)")


def _severity(agreement, needs_review: bool) -> str:
    """Mức độ cần soi: none/low/medium/high theo độ đồng thuận 2 engine."""
    if not needs_review:
        return "none"
    if agreement is None:
        return "unknown"
    if agreement < 0.80:
        return "high"
    if agreement < 0.95:
        return "medium"
    return "low"


def _book_meta(pages) -> dict:
    """Trích dịch giả / hiệu đính từ TRANG BÌA (best-effort, tên có thể còn lỗi OCR).

    Chỉ quét 2 trang đầu (bìa), block phải BẮT ĐẦU bằng nhãn (tránh dòng thân/
    'Tổ Phiên dịch Viện Sử học'), terminator mờ 'Hiệu đ' (OCR 'đính'/'định').
    """
    out = {"translators": None, "editor": None}
    for p in pages[:2]:
        for b in p["blocks"]:
            t = (b.get("voted_content") or "").strip()
            if out["translators"] is None and t.startswith("Phiên dịch") and ":" in t:
                seg = re.split(r"Hiệu\s*đ", t.split(":", 1)[1])[0]
                names = [n.strip() for n in re.split(r"[,\n]", seg)
                         if len(n.strip()) > 2]
                out["translators"] = names[:12] or None   # chặn an toàn
            m = re.search(r"Hiệu\s*đ\w*\s*:\s*([^\n,]+)", t)
            if out["editor"] is None and m:
                out["editor"] = m.group(1).strip()
    return out


def _fascicle_map(ordered_pages) -> dict:
    """Map {page_index -> fascicle} — XẤP XỈ (số quyển chuẩn lấy từ 卷 file Hán).

    Neo vào số La Mã marker ĐẦU (biên tập thường đọc đúng) rồi tăng đều +1 mỗi
    trang mở quyển. Đơn giản, minh bạch, liên tục. Sai số ±1-2/tập do OCR đôi khi
    sót marker hoặc đọc sai số La Mã giữa -> đừng coi là số quyển tuyệt đối.
    """
    markers = [(p["page_index"], detect_fascicle(p["blocks"]))
               for p in ordered_pages]
    markers = [(pg, r) for pg, r in markers if r is not None]
    if not markers:
        return {}
    base = markers[0][1]
    marker_fasc = {pg: base + i for i, (pg, _) in enumerate(markers)}
    page_fasc, cur = {}, None
    for p in ordered_pages:
        pg = p["page_index"]
        if pg in marker_fasc:
            cur = marker_fasc[pg]
        page_fasc[pg] = cur
    return page_fasc


def _continues(text: str) -> bool:
    """True nếu đoạn KHÔNG kết thúc bằng dấu câu cuối câu -> nối sang trang sau."""
    t = (text or "").rstrip()
    return bool(t) and t[-1] not in _TERMINAL


def _ordered(blocks):
    keep = [b for b in blocks if b["type"] in ("text", "title", "subtitle")]
    keep.sort(key=lambda b: (b["order"] is None,
                             b["order"] if b["order"] is not None else 0))
    return keep


def finalize(pages, volume, meta) -> dict:
    pages = sorted(pages, key=lambda p: p["page_index"])
    page_fasc = _fascicle_map(pages)
    content: list = []
    fascicles: set = set()
    ky_votes: list = []          # để xác định kỷ (紀) của tập
    prev_entry = None            # unit 'entry' gần nhất, ứng viên nối trang
    seq: dict = {}
    book = _book_meta(pages)

    for page in pages:
        blocks = page["blocks"]
        cur_fasc = page_fasc.get(page["page_index"])
        if cur_fasc is not None:
            fascicles.add(cur_fasc)
        # GIỮ trang content + front_matter (上諭/表/...); BỎ bìa/trống.
        if classify_page_type(blocks, cur_fasc) not in ("content", "front_matter"):
            prev_entry = None    # ngắt nối trang qua bìa/trống
            continue

        for i, b in enumerate(_ordered(blocks)):
            text = b["voted_content"] or ""
            if is_toc_line(text):            # #3 bỏ dòng mục lục
                continue
            nr = b.get("vote_meta", {}).get("needs_review", False)
            ag = b.get("vote_meta", {}).get("agreement")
            header = b["type"] == "text" and is_fascicle_header(text)  # #2

            if (i == 0 and prev_entry is not None and b["type"] == "text"
                    and not header and _continues(prev_entry["text"])):
                prev_entry["text"] += " " + text
                pg = page["page_index"]
                if pg not in prev_entry["provenance"]["pages"]:
                    prev_entry["provenance"]["pages"].append(pg)
                prev_entry["needs_review"] = prev_entry["needs_review"] or nr
                ags = [a for a in (prev_entry.get("agreement"), ag)
                       if a is not None]
                prev_entry["agreement"] = min(ags) if ags else None
                prev_entry["review_severity"] = _severity(
                    prev_entry["agreement"], prev_entry["needs_review"])
                unit = prev_entry
            else:
                if header:
                    typ = "fascicle_header"
                    k = detect_ky(text)
                    if k:
                        ky_votes.append(k)
                elif b["type"] == "text":
                    typ = "entry"
                else:
                    typ = b["type"]
                key = cur_fasc if cur_fasc is not None else "front"
                prefix = f"q{cur_fasc}" if cur_fasc is not None else "front"
                seq[key] = seq.get(key, 0) + 1
                unit = {
                    "id": f"{prefix}_{seq[key]:03d}",
                    "type": typ,
                    "fascicle": cur_fasc,
                    "text": text,
                    "needs_review": nr,
                    "agreement": ag,
                    "review_severity": _severity(ag, nr),
                    "provenance": {"pages": [page["page_index"]]},
                }
                if typ == "entry":
                    dm = extract_date(text)
                    if dm:
                        unit["date_marker"] = dm
                content.append(unit)

            prev_entry = unit if unit["type"] == "entry" else None

    ky = max(set(ky_votes), key=ky_votes.count) if ky_votes else None
    sev = {}
    for u in content:
        sev[u["review_severity"]] = sev.get(u["review_severity"], 0) + 1
    return {
        "metadata": {
            "title": "Đại Nam Thực Lục",
            "volume": volume,
            "author": "Quốc Sử Quán Triều Nguyễn",
            "publisher": "Nhà Xuất Bản Giáo Dục",
            "translators": book["translators"],
            "editor": book["editor"],
            "ky": ky,                       # 紀: tập4/5 = 2 (第二紀), tập6 = 3
            "sources": meta.get("sources"),
            "vote_method": meta.get("vote_method"),
            "fascicle_range": ([min(fascicles), max(fascicles)]
                               if fascicles else None),
            "fascicle_note": ("XẤP XỈ từ OCR (số La Mã có thể sai + đôi khi sót "
                              "marker, ±1-2/tập). Số quyển CHUẨN = 卷 trong file "
                              "Hán (nhánh 2)."),
            "n_content_units": len(content),
            "needs_review_count": sum(1 for u in content if u["needs_review"]),
            "review_severity_counts": sev,
        },
        "content": content,
    }
