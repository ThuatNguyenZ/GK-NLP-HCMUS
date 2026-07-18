# han_extract — Nhánh 2 (C1 extract + C2 reflow chữ Hán)

Trích chữ Hán của tập 4/5/6 từ `Đại Nam Thực Lục - 大南寔錄_full.txt`, reflow (nối
dòng ngắt-cột) và tách theo mốc niên đại. Đầu ra JSON để bước C3 ghép với bản Việt.

## 1. Yêu cầu
- Python 3.11+ (chỉ thư viện chuẩn). `pytest` để chạy test.
- Chạy từ thư mục gốc dự án.

## 2. Chạy (1 tập)
```bash
python -m han_extract.pipeline \
  --source "Đại Nam Thực Lục - 大南寔錄_full.txt" \
  --volume 4 \
  --out "optimized_output/han/han_vol4.json"
```
Sinh `han_vol4.json` (+ `han_vol4.txt` dễ đọc). Đổi `--volume` 4/5/6.

## 3. Phạm vi 卷 (đã xác minh từ file Hán)
| Tập | Kỷ (紀) | Dải 卷 |
|-----|---------|--------|
| 4 | 正編第二紀 (Minh Mệnh) | 卷117–176 (60 quyển) |
| 5 | 正編第二紀 | 卷177–220 (44 quyển) |
| 6 | 正編第三紀 (Thiệu Trị) | 卷1–72 (72 quyển) |

**Số 卷 ở đây là CHUẨN** (nguồn Hán) — dùng thay số quyển xấp xỉ của OCR (nhánh 1).

## 4. Cấu trúc đầu ra
```jsonc
{
  "metadata": { "volume":4, "ky":2, "juan_range":[117,176], "n_juan":60, ... },
  "fascicles": [
    { "juan": 117,
      "opening_date": {"lunar_year":"甲午","era":"明命","year":15,"season":"春","month":1},
      "n_groups": 1,
      "groups": [ {"date_han":"春正月", "text":"甲午明命十五年 〈 淸道光十四年 〉 春正月朔..."} ] }
  ]
}
```
- Mỗi 卷 ≈ 1 tháng → thường 1 group. `groups` tách thêm khi quyển span nhiều tháng.
- Chú giải `〈 … 〉` giữ INLINE (khớp "(…)" bản Việt).

## 5. Test
```bash
python -m pytest han_extract/tests/ -q
```

## 6. Module
```
extract.py    # C1: cắt 卷 theo dải của tập (bỏ front matter / kỷ khác)
reflow.py     # C2: nối dòng ngắt-cột; parse niên đại mở quyển; tách theo mùa+tháng
pipeline.py   # CLI -> JSON (+ .txt)
```

## 7. Còn lại (C3 — chưa làm)
Ghép `fascicles` Hán với `content_vol{N}.json` (Việt) theo 卷 + thứ tự mục + neo niên
đại → xuất `bilingual_vol{N}.txt` (dòng Hán / dòng Việt). Xem `optimized_output/HANDOFF.md`.
