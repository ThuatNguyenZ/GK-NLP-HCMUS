"""CLI nhánh 2 (C1 + C2): extract + reflow chữ Hán 1 tập -> JSON (+ .txt).

Ví dụ:
  python -m han_extract.pipeline \
    --source "Đại Nam Thực Lục - 大南寔錄_full.txt" \
    --volume 4 \
    --out "optimized_output/han/han_vol4.json"
"""
from __future__ import annotations

import argparse
import io
import json
import os

from .extract import load, juan_bodies, TAP_RANGE
from .reflow import reflow, parse_opening, split_by_month

KY_NAME = {2: "正編第二紀", 3: "正編第三紀"}


def build(source: str, volume: int) -> dict:
    ky, jfrom, jto = TAP_RANGE[volume]
    lines = load(source)
    bodies = juan_bodies(lines, ky, jfrom, jto)
    fascicles = []
    for jn in sorted(bodies):
        text = reflow(bodies[jn])
        groups = split_by_month(text)
        fascicles.append({
            "juan": jn,
            "opening_date": parse_opening(text),
            "n_groups": len(groups),
            "groups": groups,
        })
    return {
        "metadata": {
            "title": "大南寔錄",
            "volume": volume,
            "ky": ky,
            "ky_name": KY_NAME.get(ky),
            "juan_range": [jfrom, jto],
            "n_juan": len(fascicles),
            "source": os.path.basename(source),
        },
        "fascicles": fascicles,
    }


def write_txt(data: dict, path: str) -> None:
    """Bản .txt dễ đọc: '# 卷NNN' + mỗi nhóm cách dòng trống."""
    with io.open(path, "w", encoding="utf-8") as f:
        for fa in data["fascicles"]:
            f.write(f"# 卷{fa['juan']}\n\n")
            for g in fa["groups"]:
                f.write(g["text"] + "\n\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True, help="file 大南寔錄_full.txt")
    ap.add_argument("--volume", type=int, required=True, choices=[4, 5, 6])
    ap.add_argument("--out", required=True, help="đường dẫn JSON đầu ra")
    a = ap.parse_args()
    data = build(a.source, a.volume)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(data, io.open(a.out, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    write_txt(data, a.out.rsplit(".", 1)[0] + ".txt")
    print(json.dumps(data["metadata"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
