"""CLI C3 — report (Stage 1) -> align (Stage 2, mức CÂU) -> xuất output chuẩn thầy.

Sinh 3 file theo `--matacpham` (mã tác phẩm):
  [matacpham]_raw.txt       — OCR thô (bản voted) phía Việt
  [matacpham]_parallel.tsv  — pair_id\\than_sentence\\tviet_sentence
  [matacpham]_parallel.xlsx — bản Excel + cột phụ trợ rà soát

Ví dụ:
  python -m validation.pipeline \
    --han optimized_output/han/han_vol4.json \
    --viet optimized_output/final/content_vol4.json \
    --matacpham DNTL04 \
    --out-report validation/report_vol4.json \
    --out-dir optimized_output/parallel
"""
from __future__ import annotations

import argparse
import io
import json
import os
import sys

from .align import align_juan
from .export import (write_bilingual, write_parallel_tsv, write_parallel_xlsx,
                     write_raw_txt)
from .report import build_report, print_summary


def run(han_data: dict, viet_data: dict):
    report = build_report(han_data, viet_data)
    content_by_id = {c["id"]: c for c in viet_data["content"]}
    han_by_juan = {f["juan"]: f for f in han_data["fascicles"]}

    pairs_by_juan = {}
    n_anchored, n_interp, n_needs_review = 0, 0, 0
    for m in report.matches:
        entries = [content_by_id[i] for i in m.entry_ids]
        pairs = align_juan(han_by_juan[m.juan], entries, m.match_method)
        pairs_by_juan[m.juan] = pairs
        for p in pairs:
            if p.alignment_method == "anchor-hv":
                n_anchored += 1
            else:
                n_interp += 1
            if p.needs_review:
                n_needs_review += 1

    front_matter_texts = [
        content_by_id[cid]["text"] for cid in report.skipped_front_matter_ids
        if content_by_id[cid]["type"] == "entry"
    ]
    stats = {
        "n_pairs": n_anchored + n_interp,
        "n_anchored": n_anchored,
        "n_interpolated": n_interp,
        "n_needs_review": n_needs_review,
    }
    return report, pairs_by_juan, front_matter_texts, stats


def assign_pair_ids(pairs_by_juan: dict, matacpham: str) -> list:
    """Gán pair_id tuần tự theo thứ tự 卷 tăng dần -> trả list phẳng đã sắp."""
    flat = []
    seq = 0
    for juan in sorted(pairs_by_juan):
        for p in pairs_by_juan[juan]:
            seq += 1
            p.pair_id = f"{matacpham}-{seq:04d}"
            flat.append(p)
    return flat


def main():
    # Console Windows mặc định (cp1252) không in được tiếng Việt/Hán -> ép UTF-8.
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    ap = argparse.ArgumentParser()
    ap.add_argument("--han", required=True)
    ap.add_argument("--viet", required=True)
    ap.add_argument("--matacpham", required=True, help="mã tác phẩm, vd DNTL04")
    ap.add_argument("--out-report", required=True)
    ap.add_argument("--out-dir", default="optimized_output/parallel",
                    help="thư mục ghi [matacpham]_raw.txt / _parallel.tsv / _parallel.xlsx")
    ap.add_argument("--out-bilingual", default=None,
                    help="(tùy chọn) vẫn ghi bilingual_vol{N}.txt để tương thích ngược")
    a = ap.parse_args()

    han_data = json.load(io.open(a.han, encoding="utf-8"))
    viet_data = json.load(io.open(a.viet, encoding="utf-8"))

    report, pairs_by_juan, front_matter_texts, stats = run(han_data, viet_data)
    pairs = assign_pair_ids(pairs_by_juan, a.matacpham)

    os.makedirs(os.path.dirname(a.out_report) or ".", exist_ok=True)
    json.dump(report.to_json(), io.open(a.out_report, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    os.makedirs(a.out_dir, exist_ok=True)
    raw_path = os.path.join(a.out_dir, f"{a.matacpham}_raw.txt")
    tsv_path = os.path.join(a.out_dir, f"{a.matacpham}_parallel.tsv")
    xlsx_path = os.path.join(a.out_dir, f"{a.matacpham}_parallel.xlsx")
    write_raw_txt(viet_data, raw_path)
    write_parallel_tsv(pairs, tsv_path)
    try:
        write_parallel_xlsx(pairs, xlsx_path)
        xlsx_note = None
    except PermissionError:
        # thường do file .xlsx đang mở trong Excel -> không crash, giữ tsv/raw
        xlsx_note = (f"  ⚠ Không ghi được {xlsx_path} (đang mở trong Excel?). "
                     f"Đóng file rồi chạy lại; .tsv/.raw đã cập nhật.")

    if a.out_bilingual:
        os.makedirs(os.path.dirname(a.out_bilingual) or ".", exist_ok=True)
        write_bilingual(pairs_by_juan, front_matter_texts, a.out_bilingual)

    print_summary(report)
    print(f"  Cặp câu song ngữ: {stats['n_pairs']} "
          f"({stats['n_anchored']} có neo, "
          f"{stats['n_interpolated']} nội suy), "
          f"needs_review={stats['n_needs_review']}")
    print(f"  Đã ghi: {raw_path}")
    print(f"          {tsv_path}")
    if xlsx_note:
        print(xlsx_note)
    else:
        print(f"          {xlsx_path}")


if __name__ == "__main__":
    main()
