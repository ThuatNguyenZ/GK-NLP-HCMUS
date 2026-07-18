"""Stage 2 — xuất bilingual_vol{N}.txt theo mẫu optimized_output/samples/sample_bilingual.txt."""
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
