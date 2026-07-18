"""CLI B4+B5: đọc voting JSONL -> OUTPUT CUỐI content-only (JSON).

Ví dụ:
  python -m ocr_vote.finalize \
    --voting "optimized_output/intermediate/voted_vol4.jsonl" \
    --out    "optimized_output/final/content_vol4.json" \
    --volume 4
"""
from __future__ import annotations

import argparse
import json
import os
import re

from .content import finalize


def _load_meta(voting_path: str) -> dict:
    meta_path = voting_path.rsplit(".", 1)[0] + ".meta.json"
    if os.path.exists(meta_path):
        return json.load(open(meta_path, encoding="utf-8"))
    return {}


def run(voting_path: str, out_path: str, volume: int) -> dict:
    pages = [json.loads(l) for l in open(voting_path, encoding="utf-8")]
    meta = _load_meta(voting_path)
    result = finalize(pages, volume, meta)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    json.dump(result, open(out_path, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    return result["metadata"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--voting", required=True, help="JSONL từ ocr_vote.pipeline")
    ap.add_argument("--out", required=True, help="JSON content-only đầu ra")
    ap.add_argument("--volume", type=int, default=None)
    a = ap.parse_args()
    vol = a.volume
    if vol is None:
        m = re.search(r"vol(\d+)", a.voting)
        vol = int(m.group(1)) if m else 0
    meta = run(a.voting, a.out, vol)
    print(json.dumps(meta, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
