"""Stage 2 — xuất kết quả dóng hàng.

- `write_bilingual`  : bilingual_vol{N}.txt (tương thích ngược, mỗi cặp 2 dòng).
- `write_raw_txt`    : [matacpham]_raw.txt   — OCR thô (bản voted) phía Việt.
- `write_parallel_tsv`: [matacpham]_parallel.tsv — pair_id\\than\\tviet (đúng format thầy).
- `write_parallel_xlsx`: [matacpham]_parallel.xlsx — bản Excel + cột phụ trợ rà soát.
"""
from __future__ import annotations

import io


def write_bilingual(pairs_by_juan: dict, front_matter_texts: list, path: str) -> None:
    """`pairs_by_juan`: {juan -> list[EntryPair]}, đã sắp theo juan tăng dần.

    `front_matter_texts`: text Việt front-matter (tập 6, không có Hán tương ứng) —
    ghi riêng ở đầu file, đánh dấu rõ không phải cặp song ngữ.
    """
    with io.open(path, "w", encoding="utf-8") as f:
        if front_matter_texts:
            f.write("# FRONT MATTER (không có Hán tương ứng, chỉ Việt)\n\n")
            for t in front_matter_texts:
                f.write(t + "\n\n")
        for juan in sorted(pairs_by_juan):
            f.write(f"# 卷{juan}\n\n")
            for p in pairs_by_juan[juan]:
                f.write(p.han_text + "\n")
                f.write(p.viet_text + "\n\n")


def _san(s: str) -> str:
    """Bỏ tab/xuống dòng trong 1 ô để không phá cấu trúc TSV."""
    return (s or "").replace("\t", " ").replace("\r", " ").replace("\n", " ").strip()


def write_raw_txt(viet_data: dict, path: str) -> None:
    """OCR thô phía Việt: nối text mọi content unit theo thứ tự đọc (mỗi unit 1 dòng)."""
    with io.open(path, "w", encoding="utf-8") as f:
        for c in viet_data.get("content", []):
            t = (c.get("text") or "").strip()
            if t:
                f.write(t + "\n")


def write_parallel_tsv(pairs: list, path: str) -> None:
    """Mỗi dòng: pair_id\\than_sentence\\tviet_sentence (đúng 3 cột, không header)."""
    with io.open(path, "w", encoding="utf-8", newline="") as f:
        for p in pairs:
            f.write(f"{_san(p.pair_id)}\t{_san(p.han_text)}\t{_san(p.viet_text)}\n")


def write_parallel_xlsx(pairs: list, path: str) -> None:
    """Bản Excel: pair_id | han_sentence | viet_sentence | juan | alignment_method
    | needs_review. Ba cột đầu là bắt buộc; các cột sau phụ trợ rà soát tay."""
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "parallel"
    ws.append(["pair_id", "han_sentence", "viet_sentence",
               "juan", "alignment_method", "needs_review"])
    ws.freeze_panes = "A2"
    for p in pairs:
        ws.append([p.pair_id, p.han_text, p.viet_text,
                   p.juan, p.alignment_method, bool(p.needs_review)])
    wb.save(path)
