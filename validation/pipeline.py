"""CLI C3 — report (Stage 1) -> align (Stage 2) -> export song ngữ, cho 1 tập.

Ví dụ:
  python -m validation.pipeline \
    --han optimized_output/han/han_vol4.json \
    --viet optimized_output/final/content_vol4.json \
    --out-report validation/report_vol4.json \
    --out-bilingual optimized_output/bilingual/bilingual_vol4.txt
"""
from __future__ import annotations

import argparse
import io
import json
import os

from .align import align_juan
from .export import write_bilingual
from .report import build_report, print_summary


def run(han_data: dict, viet_data: dict):
    report = build_report(han_data, viet_data)
    content_by_id = {c["id"]: c for c in viet_data["content"]}
    han_by_juan = {f["juan"]: f for f in han_data["fascicles"]}

    pairs_by_juan = {}
    n_anchor_pairs, n_ratio_pairs, n_needs_review = 0, 0, 0
    for m in report.matches:
        entries = [content_by_id[i] for i in m.entry_ids]
        pairs = align_juan(han_by_juan[m.juan], entries, m.match_method)
        pairs_by_juan[m.juan] = pairs
        for p in pairs:
            if p.alignment_method == "anchor+ratio":
                n_anchor_pairs += 1
            else:
                n_ratio_pairs += 1
            if p.needs_review:
                n_needs_review += 1

    front_matter_texts = [
        content_by_id[cid]["text"] for cid in report.skipped_front_matter_ids
        if content_by_id[cid]["type"] == "entry"
    ]
    stats = {
        "n_pairs": n_anchor_pairs + n_ratio_pairs,
        "n_anchor_ratio_pairs": n_anchor_pairs,
        "n_ratio_only_pairs": n_ratio_pairs,
        "n_needs_review": n_needs_review,
    }
    return report, pairs_by_juan, front_matter_texts, stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--han", required=True)
    ap.add_argument("--viet", required=True)
    ap.add_argument("--out-report", required=True)
    ap.add_argument("--out-bilingual", required=True)
    a = ap.parse_args()

    han_data = json.load(io.open(a.han, encoding="utf-8"))
    viet_data = json.load(io.open(a.viet, encoding="utf-8"))

    report, pairs_by_juan, front_matter_texts, stats = run(han_data, viet_data)

    os.makedirs(os.path.dirname(a.out_report) or ".", exist_ok=True)
    json.dump(report.to_json(), io.open(a.out_report, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    os.makedirs(os.path.dirname(a.out_bilingual) or ".", exist_ok=True)
    write_bilingual(pairs_by_juan, front_matter_texts, a.out_bilingual)

    print_summary(report)
    print(f"  Cặp song ngữ: {stats['n_pairs']} "
          f"({stats['n_anchor_ratio_pairs']} anchor+ratio, "
          f"{stats['n_ratio_only_pairs']} ratio-only), "
          f"needs_review={stats['n_needs_review']}")


if __name__ == "__main__":
    main()
