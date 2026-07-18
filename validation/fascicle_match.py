"""Stage 1 — khớp quyển 卷 (Hán, chuẩn) với khối entry liên tục (Việt, ước lượng).

Không tin số `fascicle` Việt tuyệt đối (OCR có thể lệch ±1-2). Chiến lược:
1. Cắt content Việt thành các "khối liên tục theo giá trị `fascicle`" — mỗi lần
   giá trị đổi là 1 khối mới. Số khối này rất gần `n_juan` Hán (đã đo thực tế:
   vol4 59↔60, vol5 43↔44, vol6 74↔72) — tốt hơn nhiều so với đếm
   `type=fascicle_header` (20/5/45), vốn quá thưa và có false positive.
2. Vì số khối có thể lệch ±vài so với n_juan (khối bị gộp/tách sai ở OCR),
   dùng anchor `fascicle_header` HỢP LỆ (số La Mã, khớp đúng vị trí đầu dòng,
   tăng dần) làm mốc tin cậy cao để chia lại các khối xung quanh theo tỷ lệ
   độ dài Hán khi số khối giữa 2 anchor không khớp số juan giữa 2 anchor đó.
"""
from __future__ import annotations

import statistics

from ocr_vote.enrich import _FASC_RE, roman_to_int

from .schema import FascicleMatch


def _header_anchors(content, jfrom, jto):
    """Các `fascicle_header` hợp lệ: đúng 1 số La Mã, ở đầu dòng, tăng dần, trong dải juan."""
    anchors = []
    last = 0
    for i, c in enumerate(content):
        if c["type"] != "fascicle_header":
            continue
        matches = list(_FASC_RE.finditer(c["text"].upper()))
        if len(matches) != 1 or matches[0].start() > 20:
            continue          # nhiều lần khớp/khớp giữa dòng -> dòng Mục lục, không phải header
        v = roman_to_int(matches[0].group(1))
        if v is None or not (jfrom <= v <= jto) or v <= last:
            continue           # ngoài dải, hoặc không tăng dần (OCR đọc trùng/lùi số)
        anchors.append((i, v))
        last = v
    return anchors


def _fascicle_blocks(content):
    """Cắt content thành khối liên tục theo giá trị `fascicle` (bỏ qua unit fascicle=None)."""
    blocks = []       # list of (start_idx, end_idx_exclusive, list[entry units])
    cur_val, cur_start, cur_entries = None, None, []
    for i, c in enumerate(content):
        f = c["fascicle"]
        if f is None:
            continue
        if f != cur_val:
            if cur_val is not None:
                blocks.append((cur_start, i, cur_val, cur_entries))
            cur_val, cur_start, cur_entries = f, i, []
        if c["type"] == "entry":
            cur_entries.append(c)
    if cur_val is not None:
        blocks.append((cur_start, len(content), cur_val, cur_entries))
    return blocks


def _split_entries_by_ratio(entries, n_parts, han_lens):
    """Chia 1 danh sách entry Việt thành n_parts nhóm con theo tỷ lệ độ dài Hán `han_lens`.

    Dùng độ dài tích lũy tiếng Việt để tìm điểm cắt gần nhất với mốc tỷ lệ kỳ vọng.
    """
    if n_parts <= 1 or not entries:
        return [entries]
    total_han = sum(han_lens)
    cum_viet = []
    acc = 0
    for e in entries:
        acc += len(e["text"])
        cum_viet.append(acc)
    total_viet = cum_viet[-1] if cum_viet else 0
    cum_han = []
    acc = 0
    for hl in han_lens:
        acc += hl
        cum_han.append(acc)
    groups, start = [], 0
    for k in range(n_parts - 1):
        target = (cum_han[k] / total_han) * total_viet if total_han else 0
        cut = min(range(start, len(entries)),
                  key=lambda idx: abs(cum_viet[idx] - target)) + 1
        cut = max(cut, start + 1)
        groups.append(entries[start:cut])
        start = cut
    groups.append(entries[start:])
    return groups


def match_fascicles(content, han_fascicles, jfrom, jto) -> list:
    """Trả về list[FascicleMatch], 1 phần tử / juan Hán, theo thứ tự juan tăng dần."""
    anchors = _header_anchors(content, jfrom, jto)
    blocks = _fascicle_blocks(content)
    juans = sorted(f["juan"] for f in han_fascicles)
    han_by_juan = {f["juan"]: f for f in han_fascicles}

    anchor_pos_to_juan = dict(anchors)   # content-index -> juan Hán xác nhận
    anchor_block_idx = set()
    for pos, juan in anchors:
        for bi, (s, e, val, _entries) in enumerate(blocks):
            if s <= pos < e:
                anchor_block_idx.add(bi)
                break

    # Ghép các khối giữa 2 anchor liên tiếp (hoặc đầu/cuối tập) thành 1 nhóm,
    # rồi chia lại theo số juan thực sự nằm giữa 2 anchor đó (theo tỷ lệ độ dài Hán).
    anchor_block_list = sorted(anchor_block_idx)
    segments = []   # (block_indices, juan_start, juan_end_inclusive)
    prev_boundary_block = 0
    prev_juan = jfrom
    for bi in anchor_block_list:
        juan_at_anchor = anchor_pos_to_juan[
            next(pos for pos, j in anchors if blocks[bi][0] <= pos < blocks[bi][1])]
        segments.append((list(range(prev_boundary_block, bi)), prev_juan, juan_at_anchor - 1))
        segments.append(([bi], juan_at_anchor, juan_at_anchor))
        prev_boundary_block = bi + 1
        prev_juan = juan_at_anchor + 1
    segments.append((list(range(prev_boundary_block, len(blocks))), prev_juan, jto))

    matches_by_juan = {}
    for block_idxs, j_start, j_end in segments:
        seg_juans = [j for j in juans if j_start <= j <= j_end]
        if not seg_juans:
            continue
        seg_entries = [e for bi in block_idxs for e in blocks[bi][3]]
        is_anchor_seg = len(block_idxs) == 1 and block_idxs[0] in anchor_block_idx and len(seg_juans) == 1
        han_lens = [sum(len(g["text"]) for g in han_by_juan[j]["groups"]) for j in seg_juans]
        method = "header-anchor" if is_anchor_seg else "ratio-split"
        sub_groups = _split_entries_by_ratio(seg_entries, len(seg_juans), han_lens)
        for j, sub, han_chars in zip(seg_juans, sub_groups, han_lens):
            viet_chars = sum(len(e["text"]) for e in sub)
            ratio = viet_chars / han_chars if han_chars else None
            matches_by_juan[j] = FascicleMatch(
                juan=j,
                entry_ids=[e["id"] for e in sub],
                han_chars=han_chars,
                viet_chars=viet_chars,
                ratio=ratio,
                match_method=method,
                n_groups=han_by_juan[j]["n_groups"],
                opening_date=han_by_juan[j]["opening_date"],
                flags=[],
            )

    result = [matches_by_juan[j] for j in juans if j in matches_by_juan]
    _flag_outliers(result)
    return result


def _flag_outliers(matches: list) -> None:
    ratios = [m.ratio for m in matches if m.ratio]
    if len(ratios) < 3:
        return
    median = statistics.median(ratios)
    stdev = statistics.pstdev(ratios)
    for m in matches:
        if m.ratio is None:
            m.flags.append("no_ratio")
        elif stdev and abs(m.ratio - median) > 2 * stdev:
            m.flags.append("ratio_outlier")
        if m.n_groups > 1:
            m.flags.append("multi_group")
        if m.match_method == "ratio-split":
            m.flags.append("low_confidence_match")
