"""Stage 2 — dóng hàng câu Hán↔Việt.

Cắt text Hán liên tục thành từng phần khớp với từng CÂU Việt. Điểm cắt Hán được
xác định bằng NEO âm Hán-Việt (`anchor.py`): dò tên riêng/cụm từ khớp mờ ở cả hai
phía làm mốc cố định, nội suy tuyến tính từng-khúc giữa các neo -> chặn "trôi" của
cách cắt-theo-tỷ-lệ thuần. Nơi không có neo, nội suy suy biến về cắt theo tỷ lệ.
Không cắt giữa chú giải nội dòng `〈 … 〉`. Tổng độ dài Hán mỗi group được bảo toàn.
"""
from __future__ import annotations

from .schema import EntryPair


def _safe_cut(text: str, pos: int) -> int:
    """Dịch điểm cắt `pos` ra ngoài chú giải `〈…〉` gần nhất nếu rơi vào giữa."""
    open_pos = text.rfind("〈", 0, pos)
    if open_pos == -1:
        return pos
    close_pos = text.find("〉", open_pos)
    if close_pos == -1 or close_pos < pos:
        return pos
    return close_pos + 1


def split_by_ratio(han_text: str, lengths: list) -> list:
    """Cắt `han_text` thành `len(lengths)` phần theo tỷ lệ `lengths` (độ dài Việt).

    Tổng độ dài các phần trả về = độ dài `han_text` (không mất/thừa ký tự).
    """
    n = len(lengths)
    if n <= 1 or not han_text:
        return [han_text]
    total = sum(lengths)
    total_han = len(han_text)
    cuts = []
    acc = 0
    for l in lengths[:-1]:
        acc += l
        pos = round((acc / total) * total_han) if total else 0
        pos = _safe_cut(han_text, pos)
        cuts.append(pos)
    cuts = sorted(set(c for c in cuts if 0 < c < total_han))
    bounds = [0] + cuts + [total_han]
    parts = [han_text[a:b] for a, b in zip(bounds, bounds[1:])]
    while len(parts) < n:
        parts.append("")
    return parts


def _cut_han_by_anchors(han_text: str, sents: list) -> tuple:
    """Tính điểm cắt Hán cho từng câu Việt bằng neo âm Hán-Việt.

    Trả `(cuts, anchors_han)`: `cuts[k]..cuts[k+1]` là khoảng Hán của câu thứ k
    (bao toàn bộ text, không mất/thừa ký tự); `anchors_han` là các vị trí Hán có neo
    (để đánh giá độ tin từng câu).
    """
    from .anchor import find_anchors, map_viet_to_han

    viet_text = " ".join(sents)
    hlen, vlen = len(han_text), len(viet_text)
    anchors = find_anchors(han_text, viet_text)

    starts, pos = [], 0
    for s in sents:
        starts.append(pos)
        pos += len(s) + 1  # +1 cho khoảng trắng nối giữa các câu

    cuts = [0]
    for st in starts[1:]:
        c = _safe_cut(han_text, map_viet_to_han(anchors, hlen, vlen, st))
        cuts.append(max(c, cuts[-1]))   # ép không lùi (đơn điệu)
    cuts.append(hlen)
    return cuts, [h for h, _ in anchors]


def align_juan(han_fascicle: dict, viet_entries: list, match_method: str) -> list:
    """Ghép 1 quyển Hán (`groups[]`) với các entry Việt đã khớp -> list[EntryPair].

    Độ mịn = CÂU: mỗi entry Việt tách câu (`sentence_split`), gom phẳng theo group,
    rồi cắt Hán theo neo âm Hán-Việt (`_cut_han_by_anchors`). Câu Việt bị gán phần
    Hán RỖNG (câu nối/diễn giải mà Hán terse không có) được GỘP vào cặp liền kề để
    mọi cặp đều có Hán (cặp n Việt–1 Hán). `needs_review` bật khi entry gốc cần soi,
    HOẶC cặp không có neo trong khoảng Hán của nó (độ tin thấp).
    """
    from .season_anchor import split_entries_by_group
    from .sentence_split import split_sentences

    juan = han_fascicle["juan"]
    groups = han_fascicle["groups"]
    entry_groups = split_entries_by_group(viet_entries, len(groups))

    # An toàn: quyển nhiều group nhưng season_anchor KHÔNG tách được câu Việt cho 1
    # group (group Việt rỗng) -> gộp về 1 group (nối Hán, dùng toàn bộ entry) để
    # KHÔNG bỏ mất Hán của group đó. Anchor tự lo thứ tự trong quyển.
    if len(groups) > 1 and any(not g for g in entry_groups):
        groups = [{"text": "".join(g["text"] for g in groups)}]
        entry_groups = [viet_entries]

    pairs = []
    for group, entries in zip(groups, entry_groups):
        if not entries:
            continue
        sent_items = []  # (viet_sentence, entry, sent_index)
        for entry in entries:
            for idx, sent in enumerate(split_sentences(entry["text"])):
                sent_items.append((sent, entry, idx))
        if not sent_items:
            continue

        sents = [s for s, _, _ in sent_items]
        cuts, anchors_han = _cut_han_by_anchors(group["text"], sents)
        han_text = group["text"]

        # Gộp câu có phần Hán RỖNG vào cặp liền kề: mỗi "unit" [s..e] gồm 1 câu có
        # Hán + các câu rỗng dính theo (ưu tiên nối vào câu có Hán TRƯỚC; câu rỗng
        # đầu group nối vào câu có Hán đầu tiên). Span Hán [cuts[s], cuts[e+1]] khít
        # nhau → không mất/thừa ký tự. Kết quả: mọi cặp đều có Hán.
        units = []          # list [start_k, end_k] (inclusive)
        buf_start = None    # câu rỗng đầu group đang chờ câu có Hán đầu tiên
        for k in range(len(sent_items)):
            nonempty = bool(han_text[cuts[k]:cuts[k + 1]].strip())
            if nonempty:
                units.append([buf_start if buf_start is not None else k, k])
                buf_start = None
            elif units:
                units[-1][1] = k
            elif buf_start is None:
                buf_start = k
        if buf_start is not None:                       # cả group không có Hán (hiếm)
            if units:
                units[-1][1] = len(sent_items) - 1
            else:
                units.append([buf_start, len(sent_items) - 1])

        ai = 0  # con trỏ quét anchors_han (đã sắp tăng dần)
        for s, e in units:
            a, b = cuts[s], cuts[e + 1]
            entry = sent_items[s][1]
            viet_text = " ".join(sent_items[k][0] for k in range(s, e + 1))
            while ai < len(anchors_han) and anchors_han[ai] < a:
                ai += 1
            has_anchor = ai < len(anchors_han) and anchors_han[ai] < b
            needs_review = bool(entry.get("needs_review")) or not has_anchor
            pairs.append(EntryPair(
                juan=juan,
                han_text=han_text[a:b],
                viet_text=viet_text,
                alignment_method="anchor-hv" if has_anchor else "interpolated",
                needs_review=needs_review,
                viet_entry_id=entry["id"],
                viet_sent_index=sent_items[s][2],
            ))
    return pairs
