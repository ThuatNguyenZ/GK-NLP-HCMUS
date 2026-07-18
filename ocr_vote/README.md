# ocr_vote — Pipeline gộp nhiều engine OCR bằng voting

Gộp output nhiều engine OCR (MinerU + PaddleOCR-VL-1.6, mở rộng được) về một khuôn
chung, ghép block cùng vị trí thành `candidates[]`, rồi bỏ phiếu ký tự ra `voted_content`.

## 1. Yêu cầu
- **Python 3.11+** (pipeline chỉ dùng thư viện chuẩn: `json, glob, difflib, dataclasses`).
- `pytest` (chỉ để chạy test). Không cần cài gì thêm.
- Chạy **từ thư mục gốc dự án** `D:\Study\HCMUS\NLPupdate` (đường dẫn tương đối).

## 2. Chạy pipeline (1 tập)
```bash
python -m ocr_vote.pipeline \
  --paddle "PaddleOCR-VL-1.6/Đại Nam Thực Lục tập 4 - Quốc Sử Quán Triều Nguyễn.pdf" \
  --mineru "MinerU/Đại Nam Thực Lục tập 4 - Quốc Sử Quán Triều Nguyễn" \
  --out    "optimized_output/intermediate/voted_vol4.jsonl"
```
- `--paddle`: thư mục `*.pdf` chứa các file `*_{N}_res.json`.
- `--mineru`: thư mục tập MinerU (chứa các thư mục `pages_XXXX-YYYY/`).
- `--out`: file JSONL đầu ra (tự tạo thư mục cha).
- `--reference` (tuỳ chọn): engine ưu tiên khi hoà phiếu, mặc định `paddleocr-vl-1.6`.

In ra thống kê (số trang, block, needs_review, avg_agreement) và ghi kèm `*.meta.json`.

Đổi `tập 4` → `tập 5` / `tập 6` trong cả 3 đường dẫn để chạy tập khác.

Sau đó dựng OUTPUT CUỐI content-only (B4 enrich + B5 lọc/gộp):
```bash
python -m ocr_vote.finalize \
  --voting "optimized_output/intermediate/voted_vol4.jsonl" \
  --out    "optimized_output/final/content_vol4.json" --volume 4
```

## 3. Đọc kết quả
`voted_vol4.jsonl` — **mỗi dòng = 1 trang** JSON:
```jsonc
{
  "page_index": 2, "width": 998, "height": 1324, "page_type": null, "fascicle": null,
  "blocks": [
    { "block_id": "p2_b0", "type": "title", "order": 0, "bbox_norm": [...],
      "candidates": [ {"source":"paddleocr-vl-1.6","content":"...","bbox_norm":[...],"layout_score":0.85},
                      {"source":"mineru-hybrid","content":"...","bbox_norm":[...],"layout_score":null} ],
      "voted_content": "...",
      "vote_meta": {"method":"char-majority","n_sources":2,"agreement":0.94,"needs_review":true} }
  ]
}
```
- `voted_content`: kết quả bỏ phiếu (2 engine → tie-break lấy `reference`).
- `vote_meta.needs_review=true`: 2 engine khác nhau HOẶC chỉ 1 engine thấy block → cần soi tay.

## 4. Chạy test
```bash
python -m pytest ocr_vote/tests/ -q
```
Gồm unit (geometry/filtering/alignment/voting) + golden test trên trang 2 dữ liệu thật.

## 5. Thêm engine OCR mới (để voting đa số hoạt động thật)
1. Tạo `adapters/<engine>.py` với class có:
   - thuộc tính `source = "<tên-engine>"`
   - method `read() -> (blocks_by_page, dims_by_page)` trả `{global_page: [Block]}` với
     `bbox_norm` đã ở [0-1] (xem `adapters/mineru.py` làm mẫu).
2. Thêm vào `adapters/__init__.py` và list `adapters` trong `pipeline.py`.
3. Chạy lại — có ≥3 engine thì mở rộng `voting.py` sang bỏ phiếu **đa số theo ký tự**
   (hiện đang tie-break reference cho trường hợp 2 engine; xem TODO trong `voting.py`).

## 6. Cấu trúc module
```
adapters/{paddleocr,mineru}.py  # đọc output thô → Block chuẩn hoá
normalize.py                    # gom theo global_page cho từng engine
filtering.py                    # giữ text/title/subtitle, bỏ header/footer/số trang/ảnh/footnote
alignment.py                    # ghép block giữa engine (IoU bbox_norm + similarity)
voting.py                       # vote char-level + tie-break → voted_content
pipeline.py                     # CLI: chạy toàn bộ → JSONL
geometry.py · schema.py · tests/
```
