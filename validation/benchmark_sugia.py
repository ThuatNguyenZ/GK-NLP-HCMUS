"""Benchmark ĐỘC LẬP (không vào pipeline chính) — chạy Stage 1+2 thật
(`pipeline.run`, cùng đường Hán↔Việt đã dóng hàng như file `bilingual_vol{N}.txt`),
rồi lấy ranh giới entry Việt trong output pipeline đó so với ranh giới đoạn văn
thật trong bản dịch sugia.vn (PDF có text layer sạch, không lỗi OCR) làm ground
truth. Đây là thước đo trực tiếp cho câu hỏi "output Việt cuối cùng của pipeline
có thực sự khớp bản dịch tốt hay không" — không phải chỉ nội bộ report Stage 1.

Không sinh output chính thức, không sửa dữ liệu pipeline.

Ví dụ:
  python -m validation.benchmark_sugia \
    --han optimized_output/han/han_vol4.json \
    --viet optimized_output/final/content_vol4.json
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import unicodedata

import pypdf

from .pipeline import run as run_pipeline
from .report import TAP_RANGE

_BRONZE_DIR_DEFAULT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "bronze", "sugia.vn - pdf with text")

_PDF_NAME = {4: "DAI-NAM-THUC-LUC-Tap04.pdf", 5: "DAI-NAM-THUC-LUC-Tap05.pdf",
             6: "DAI-NAM-THUC-LUC-Tap06.pdf"}

# Quyển mẫu để benchmark: trộn header-anchor và ratio-split (kể cả multi-group,
# kể cả outlier tỷ lệ cao) để không chỉ đánh giá trên trường hợp dễ.
DEFAULT_SAMPLES = {
    4: [117, 141],   # 117: header-anchor; 141: ratio-split, multi-group
    5: [205, 177],   # 205: header-anchor; 177: ratio-split
    6: [5, 1, 47],   # 5: header-anchor; 1: ratio-split đầu tập; 47: ratio-split, outlier tỷ lệ
}

# Heading sạch trong sugia.vn: "... kỷ - Quyển <La Mã>" — không dấu OCR nên chỉ cần
# số La Mã tăng dần liên tục (không cần lọc dòng Mục lục như enrich.is_fascicle_header).
_HEADER_RE = re.compile(r"ky\s*-\s*quy[eê]n\s+([ivxlcdm]+)\b", re.I)
_RVAL = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100, "d": 500, "m": 1000}


def _strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s)
                   if unicodedata.category(c) != "Mn")


def _roman_to_int(s: str):
    s = s.lower()
    if not s or any(c not in _RVAL for c in s):
        return None
    total, prev = 0, 0
    for c in reversed(s):
        v = _RVAL[c]
        total += -v if v < prev else v
        prev = max(prev, v)
    return total


def find_juan_pages(pdf_path: str, jfrom: int, jto: int):
    """Quét text layer PDF sugia.vn -> {juan: trang mở đầu}, chỉ nhận số La Mã tăng
    dần liên tục trong [jfrom, jto] (loại các match giả nằm giữa văn bản thường)."""
    reader = pypdf.PdfReader(pdf_path)
    pages_text = [p.extract_text() or "" for p in reader.pages]
    anchors = {}
    last = 0
    for i, t in enumerate(pages_text):
        ta = _strip_accents(t).lower()
        m = _HEADER_RE.search(ta)
        if not m:
            continue
        n = _roman_to_int(m.group(1))
        if n is None or not (jfrom <= n <= jto) or n <= last:
            continue
        anchors[n] = i
        last = n
    return anchors, pages_text


def extract_juan_text(pages_text: list, anchors: dict, juan: int) -> str:
    """Nối text các trang từ heading của `juan` đến ngay trước heading quyển kế tiếp
    có anchor. Trả về "" nếu `juan` không có anchor (không benchmark được quyển đó)."""
    if juan not in anchors:
        return ""
    start = anchors[juan]
    later = [j for j in anchors if j > juan]
    end = anchors[min(later)] if later else len(pages_text)
    return "\n".join(pages_text[start:end])


def split_paragraphs(text: str) -> list:
    """Ngắt đoạn theo dòng trống liên tiếp (heuristic — PDF sugia.vn xuống dòng
    trống giữa các đoạn văn bản)."""
    paras, cur = [], []
    for line in text.split("\n"):
        if line.strip() == "":
            if cur:
                paras.append(" ".join(cur))
                cur = []
        else:
            cur.append(line.strip())
    if cur:
        paras.append(" ".join(cur))
    # Bỏ 2-3 đoạn tiêu đề đầu (Chính biên / <kỷ> - Quyển .../ Thực lục về ...) —
    # không phải nội dung, không nên tính vào ranh giới đoạn.
    while paras and len(paras[0]) < 40:
        paras.pop(0)
    return paras


def boundary_fractions(lengths: list) -> list:
    """Độ dài từng đoạn -> vị trí ranh giới tích lũy dạng tỷ lệ (0..1), bỏ ranh
    giới cuối (luôn = 1.0, không mang thông tin)."""
    total = sum(lengths)
    if not total:
        return []
    acc, out = 0, []
    for l in lengths[:-1]:
        acc += l
        out.append(acc / total)
    return out


def compare_boundaries(ours: list, truth: list, tol: float = 0.03) -> dict:
    """So `ours` (ranh giới entry Việt OCR — mốc chia tỷ lệ Hán) với `truth` (ranh
    giới đoạn thật từ sugia.vn), theo tỷ lệ vị trí trong quyển.

    QUAN TRỌNG: so theo THỨ HẠNG (rank-matched), không so "gần nhất trong toàn bộ
    danh sách truth". Vì `truth` thường rất dày đặc (paragraph break gần như mọi
    vài câu), so "gần nhất" sẽ luôn cho kết quả gần 100% dù `ours` là ngẫu nhiên
    (đã kiểm chứng bằng control ngẫu nhiên) — không phân biệt được tốt/xấu. So
    theo thứ hạng (`ours[i]` khớp `truth[round(i * scale)]`) mới thực sự kiểm tra
    thứ tự + vị trí tương ứng, không chỉ "có đoạn văn nào gần đó".
    `tol` = dung sai (tỷ lệ độ dài quyển) để coi 1 cặp rank-matched là "khớp"."""
    if not ours or not truth:
        return {"n_ours": len(ours), "n_truth": len(truth),
                 "mean_abs_error": None, "pct_within_tol": None}
    n_ours, n_truth = len(ours), len(truth)
    scale = (n_truth - 1) / (n_ours - 1) if n_ours > 1 else 0
    errors = []
    for i, b in enumerate(ours):
        j = round(i * scale)
        errors.append(abs(b - truth[j]))
    hits = sum(1 for e in errors if e <= tol)
    return {
        "n_ours": n_ours,
        "n_truth": n_truth,
        "mean_abs_error": sum(errors) / len(errors),
        "pct_within_tol": hits / len(ours),
    }


def han_integrity(pairs: list, han_fascicle: dict) -> dict:
    """Kiểm tra tổng độ dài các đoạn Hán đã cắt (EntryPair.han_text) có khớp đúng
    tổng độ dài Hán gốc (han_fascicle["groups"]) hay không — tự-nhất-quán nội bộ
    của `align.split_by_ratio`/`_safe_cut`, không cần ground truth ngoài. Lệch ở
    đây nghĩa là bug cắt mất/thừa ký tự, không phải vấn đề chất lượng dóng hàng."""
    expected = sum(len(g["text"]) for g in han_fascicle["groups"])
    actual = sum(len(p.han_text) for p in pairs)
    return {"han_chars_expected": expected, "han_chars_actual": actual,
            "han_chars_match": expected == actual}


def benchmark_juan(juan: int, match_method: str, pairs: list, han_fascicle: dict,
                    anchors: dict, pages_text: list) -> dict:
    """`pairs`: list[EntryPair] của quyển này, đúng thứ tự xuất ra trong
    `bilingual_vol{N}.txt` — ranh giới `ours` lấy từ `viet_text` của các cặp này,
    KHÔNG lấy trực tiếp từ report Stage 1, để benchmark phản ánh đúng output cuối.

    So song song 2 phía cho cùng quyển: (a) độ dài Hán được bảo toàn qua Stage 2
    (`han_integrity`, tự-nhất-quán, không cần ground truth) và (b) ranh giới Việt
    khớp đoạn văn thật sugia.vn (ground truth) — để hình dung output Việt cuối
    cùng của pipeline tốt tới đâu, không chỉ nội bộ report Stage 1."""
    result = han_integrity(pairs, han_fascicle)

    our_lengths = [len(p.viet_text) for p in pairs]
    our_boundaries = boundary_fractions(our_lengths)

    truth_text = extract_juan_text(pages_text, anchors, juan)
    if not truth_text:
        result.update(juan=juan, match_method=match_method,
                       skipped="quyển này không có heading trong sugia.vn (không benchmark được)")
        return result
    truth_paras = split_paragraphs(truth_text)
    truth_boundaries = boundary_fractions([len(p) for p in truth_paras])

    result.update(compare_boundaries(our_boundaries, truth_boundaries))
    result.update(juan=juan, match_method=match_method)
    return result


def run_volume(volume: int, han_data: dict, viet_data: dict, juans: list,
                bronze_dir: str) -> list:
    jfrom, jto = TAP_RANGE[volume]
    pdf_path = os.path.join(bronze_dir, _PDF_NAME[volume])
    anchors, pages_text = find_juan_pages(pdf_path, jfrom, jto)

    report, pairs_by_juan, _front_matter, _stats = run_pipeline(han_data, viet_data)
    match_method_by_juan = {m.juan: m.match_method for m in report.matches}
    han_by_juan = {f["juan"]: f for f in han_data["fascicles"]}

    results = []
    for juan in juans:
        pairs = pairs_by_juan.get(juan)
        if pairs is None:
            results.append({"juan": juan, "skipped": "không có trong report (ngoài phạm vi tập)"})
            continue
        results.append(benchmark_juan(juan, match_method_by_juan[juan], pairs,
                                        han_by_juan[juan], anchors, pages_text))
    return results


def print_results(volume: int, results: list) -> None:
    print(f"--- Tập {volume} ---")
    for r in results:
        han_ok = r.get("han_chars_match")
        han_note = ("Hán: OK" if han_ok else
                    f"Hán: LỆCH ({r.get('han_chars_actual')}/{r.get('han_chars_expected')} ký tự)"
                    if han_ok is not None else "")
        if r.get("skipped"):
            print(f"  Quyển {r['juan']}: bỏ qua ({r['skipped']}){' -- ' + han_note if han_note else ''}")
            continue
        pct = r["pct_within_tol"]
        mae = r["mean_abs_error"]
        if pct is None:
            print(f"  Quyển {r['juan']} ({r['match_method']}): không đủ dữ liệu so sánh")
            continue
        print(f"  Quyển {r['juan']} ({r['match_method']}): {han_note} -- "
              f"Việt: {r['n_ours']} ranh giới ours vs {r['n_truth']} ranh giới thật, "
              f"khớp trong sai số 3%: {pct * 100:.0f}%, lệch trung bình: {mae * 100:.1f}%")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--han", required=True)
    ap.add_argument("--viet", required=True)
    ap.add_argument("--juans", help="Danh sách quyển mẫu, phân tách bởi dấu phẩy "
                                     "(mặc định: DEFAULT_SAMPLES theo tập)")
    ap.add_argument("--bronze-dir", default=_BRONZE_DIR_DEFAULT,
                     help="Thư mục chứa PDF sugia.vn")
    ap.add_argument("--out", help="Ghi kết quả benchmark ra file JSON (tuỳ chọn — "
                                   "vẫn chỉ là số liệu tham khảo, không phải output "
                                   "chính thức của pipeline)")
    a = ap.parse_args()

    han_data = json.load(io.open(a.han, encoding="utf-8"))
    viet_data = json.load(io.open(a.viet, encoding="utf-8"))
    volume = han_data["metadata"]["volume"]
    juans = ([int(x) for x in a.juans.split(",")] if a.juans
              else DEFAULT_SAMPLES[volume])

    results = run_volume(volume, han_data, viet_data, juans, a.bronze_dir)
    print_results(volume, results)

    if a.out:
        os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
        json.dump({"volume": volume, "results": results}, io.open(a.out, "w", encoding="utf-8"),
                   ensure_ascii=False, indent=2)
        print(f"  Đã ghi: {a.out}")


if __name__ == "__main__":
    main()
