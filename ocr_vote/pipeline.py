"""CLI chạy pipeline B1->B3 cho 1 tập -> JSONL (1 trang/dòng) + meta.

Ví dụ:
  python -m ocr_vote.pipeline \
    --paddle "PaddleOCR-VL-1.6/Đại Nam Thực Lục tập 4 - Quốc Sử Quán Triều Nguyễn.pdf" \
    --mineru "MinerU/Đại Nam Thực Lục tập 4 - Quốc Sử Quán Triều Nguyễn" \
    --out    "optimized_output/intermediate/voted_vol4.jsonl"
"""
from __future__ import annotations

import argparse
import json
import os

from .adapters import PaddleOCRAdapter, MinerUAdapter
from .normalize import normalize_all
from .filtering import filter_blocks
from .alignment import align_page
from .voting import vote
from .schema import Page

REFERENCE = "paddleocr-vl-1.6"
VOTE_METHOD = "char-majority"


def run(paddle_dir: str, mineru_dir: str, out_jsonl: str,
        reference_source: str = REFERENCE) -> dict:
    adapters = [PaddleOCRAdapter(paddle_dir), MinerUAdapter(mineru_dir)]

    per_page, ref_dims = normalize_all(adapters, reference_source)   # B1
    per_page = filter_blocks(per_page)                               # B1.5

    os.makedirs(os.path.dirname(out_jsonl), exist_ok=True)
    n_pages = n_blocks = n_review = 0
    ag_sum = 0.0

    with open(out_jsonl, "w", encoding="utf-8") as f:
        for g in sorted(per_page):
            pbs = align_page(g, per_page[g], reference_source)       # B2
            for pb in pbs:                                           # B3
                vote(pb, reference_source)
                n_blocks += 1
                ag_sum += pb.vote_meta.get("agreement", 0.0)
                if pb.vote_meta.get("needs_review"):
                    n_review += 1
            w, h = ref_dims.get(g, (None, None))
            page = Page(page_index=g, width=w, height=h, blocks=pbs)
            f.write(json.dumps(page.to_json(), ensure_ascii=False) + "\n")
            n_pages += 1

    meta = {
        "sources": [a.source for a in adapters],
        "reference_source": reference_source,
        "vote_method": VOTE_METHOD,
        "n_pages": n_pages,
        "n_blocks": n_blocks,
        "needs_review_count": n_review,
        "avg_agreement": round(ag_sum / n_blocks, 3) if n_blocks else None,
    }
    meta_path = out_jsonl.rsplit(".", 1)[0] + ".meta.json"
    json.dump(meta, open(meta_path, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    return meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--paddle", required=True, help="thư mục *.pdf chứa *_res.json")
    ap.add_argument("--mineru", required=True, help="thư mục tập MinerU (chứa pages_*)")
    ap.add_argument("--out", required=True, help="đường dẫn JSONL đầu ra")
    ap.add_argument("--reference", default=REFERENCE)
    a = ap.parse_args()
    meta = run(a.paddle, a.mineru, a.out, a.reference)
    print(json.dumps(meta, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
