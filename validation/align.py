"""Stage 2 — cắt đoạn Hán liên tục thành N phần theo tỷ lệ độ dài (kiểu Gale–Church),
không cắt giữa chú giải nội dòng `〈 … 〉`, rồi ghép với N entry Việt tương ứng.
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


def align_juan(han_fascicle: dict, viet_entries: list, match_method: str) -> list:
    """Ghép 1 quyển Hán (`groups[]`) với các entry Việt đã khớp -> list[EntryPair]."""
    from .season_anchor import split_entries_by_group

    juan = han_fascicle["juan"]
    groups = han_fascicle["groups"]
    entry_groups = split_entries_by_group(viet_entries, len(groups))
    alignment_method = "anchor+ratio" if match_method == "header-anchor" else "ratio-only"

    pairs = []
    for group, entries in zip(groups, entry_groups):
        if not entries:
            continue
        lengths = [len(e["text"]) for e in entries]
        han_parts = split_by_ratio(group["text"], lengths)
        for entry, han_part in zip(entries, han_parts):
            needs_review = bool(entry.get("needs_review")) or match_method == "ratio-split"
            pairs.append(EntryPair(
                juan=juan,
                han_text=han_part,
                viet_text=entry["text"],
                alignment_method=alignment_method,
                needs_review=needs_review,
                viet_entry_id=entry["id"],
            ))
    return pairs
