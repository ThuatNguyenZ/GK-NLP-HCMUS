"""Stage 1 CLI — đối chiếu Hán/Việt, xuất report_vol{N}.json (KHÔNG sửa dữ liệu gốc).

Ví dụ:
  python -m validation.report \
    --han optimized_output/han/han_vol4.json \
    --viet optimized_output/final/content_vol4.json \
    --out validation/report_vol4.json
"""
from __future__ import annotations

import argparse
import io
import json
import os
import statistics

from .fascicle_match import match_fascicles
from .schema import VolumeReport

TAP_RANGE = {4: (117, 176), 5: (177, 220), 6: (1, 72)}


def _drop_back_matter(content: list) -> list:
    """Cắt bỏ "BẰNG/BẢNG SÁCH DẪN" (mục lục tên riêng + thông tin NXB ở cuối
    sách) — không phải nội dung quyển nào, nhưng vẫn mang giá trị `fascicle`
    của quyển cuối tập nên nếu để lẫn sẽ bị `ratio-split` gán nhầm vào quyển
    cuối (ví dụ tập 5, quyển 220)."""
    for i, c in enumerate(content):
        if c["type"] == "title" and "SÁCH DẪN" in c["text"].upper():
            return content[:i]
    return content


def build_report(han_data: dict, viet_data: dict) -> VolumeReport:
    volume = han_data["metadata"]["volume"]
    jfrom, jto = TAP_RANGE[volume]
    content = _drop_back_matter(viet_data["content"])
    matches = match_fascicles(content, han_data["fascicles"], jfrom, jto)

    ratios = [m.ratio for m in matches if m.ratio]
    skipped = [c["id"] for c in content if c["fascicle"] is None]

    return VolumeReport(
        volume=volume,
        n_juan=len(han_data["fascicles"]),
        n_matched=len(matches),
        n_header_anchor=sum(1 for m in matches if m.match_method == "header-anchor"),
        n_ratio_split=sum(1 for m in matches if m.match_method == "ratio-split"),
        ratio_median=statistics.median(ratios) if ratios else None,
        ratio_stdev=statistics.pstdev(ratios) if len(ratios) > 1 else None,
        matches=matches,
        skipped_front_matter_ids=skipped,
    )


def print_summary(report: VolumeReport) -> None:
    n_flagged = sum(1 for m in report.matches if m.flags)
    print(f"Tập {report.volume}: {report.n_matched}/{report.n_juan} quyển khớp "
          f"({report.n_header_anchor} header-anchor, {report.n_ratio_split} ratio-split)")
    print(f"  Tỷ lệ Việt/Hán: median={report.ratio_median:.2f} "
          f"stdev={report.ratio_stdev:.2f}" if report.ratio_median else "  Tỷ lệ: N/A")
    print(f"  Quyển có cờ cảnh báo: {n_flagged}/{report.n_matched}")
    print(f"  Front matter bỏ qua: {len(report.skipped_front_matter_ids)} unit")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--han", required=True)
    ap.add_argument("--viet", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    han_data = json.load(io.open(a.han, encoding="utf-8"))
    viet_data = json.load(io.open(a.viet, encoding="utf-8"))
    report = build_report(han_data, viet_data)

    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    json.dump(report.to_json(), io.open(a.out, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print_summary(report)


if __name__ == "__main__":
    main()
