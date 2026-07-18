# Bàn giao C3 — ghép song ngữ Hán ↔ Việt (Đại Nam Thực Lục)

Tài liệu tự chứa cho người làm **C3** (bước cuối): mô tả toàn bộ logic 2 nhánh đã xong,
định dạng output chi tiết của mỗi nhánh, và việc C3 phải làm để ra sản phẩm song ngữ.

---

## 0. Mục tiêu cuối cùng
Bộ sách **Đại Nam Thực Lục** (tập 4, 5, 6). Kết quả cuối = file **song ngữ**: mỗi mục sử
liệu có **dòng 1 chữ Hán** (nguyên bản) + **dòng 2 tiếng Việt** (bản dịch).

```
NHÁNH 1 (xong)  OCR nhiều engine → vote → content_vol{4,5,6}.json   (tiếng Việt)
NHÁNH 2 (xong)  大南寔錄_full.txt → extract 卷 → han_vol{4,5,6}.json  (chữ Hán)
C3 (VIỆC CỦA BẠN)  align Hán ↔ Việt → bilingual_vol{4,5,6}.txt        (Hán / Việt)
```
Sơ đồ trực quan: `optimized_output/pipeline_diagram.png`.

---

## 1. NHÁNH 1 — OCR tiếng Việt (ĐÃ XONG)

**Nguồn**: ảnh scan bản dịch tiếng Việt, OCR bằng 2 engine (MinerU + PaddleOCR-VL-1.6).
**Code**: package `ocr_vote/` (xem `ocr_vote/README.md`).

**Luồng B1→B5**:
- **B1 normalize** — mỗi engine → khuôn chung; chuẩn hoá toạ độ `bbox_norm[0-1]`; gắn `layout_score`.
- **B1.5 filter** — giữ text/title/subtitle; bỏ header/footer/số trang/ảnh/footnote.
- **B2 align** — ghép block cùng vị trí giữa các engine (IoU + độ giống + containment) → `candidates[]`.
- **B3 vote** — bỏ phiếu theo ký tự + tie-break engine ưu tiên → `voted_content`.
- **B4 enrich** — gắn `fascicle` (quyển), `ky` (紀), `date_marker`, `page_type`.
- **B5 content** — bỏ bìa/mục lục, **gộp mục cắt ngang trang**, phẳng hoá thành danh sách.

**Output nhánh 1**: `optimized_output/final/content_vol{4,5,6}.json`
```jsonc
{
  "metadata": {
    "title":"Đại Nam Thực Lục", "volume":4, "ky":2,
    "translators":[...], "editor":"Hoa Bằng",
    "fascicle_range":[117,175], "fascicle_note":"XẤP XỈ từ OCR ...",
    "n_content_units":6982, "needs_review_count":5816,
    "review_severity_counts":{"none":..,"low":..,"medium":..,"high":..}
  },
  "content": [
    { "id":"q117_004", "type":"entry", "fascicle":117,
      "text":"Giáp Ngọ, năm Minh Mệnh thứ 15 [1834] ... (tiếng Việt đã vote)",
      "date_marker":{"era":"Minh Mệnh","year":15,"western":1834},
      "needs_review":true, "agreement":0.93, "review_severity":"low",
      "provenance":{"pages":[2]} }
  ]
}
```
Ý nghĩa các trường `content[]`:
- `type`: `title` / `subtitle` / `fascicle_header` (dòng "ĐỀ NHỊ KỶ - QUYỂN…" & tên kỷ) /
  `entry` (**mục sử liệu — thứ cần ghép**). Mục front matter có `fascicle:null`.
- `text`: nội dung tiếng Việt (đã vote, đã gộp qua trang). **Đây là dòng Việt của output.**
- `fascicle`: số quyển **XẤP XỈ** (OCR đọc sai số La Mã ±1-2/tập — ĐỪNG tin tuyệt đối).
- `date_marker`: niên đại nếu mục mở đầu bằng ngày ({era, year, western}).
- `review_severity`: `high` = 2 engine lệch nặng (ưu tiên soi/ sửa bằng Hán).
- `provenance.pages`: trang gốc (truy vết).

> ⚠️ **Cảnh báo quan trọng**: `fascicle` của nhánh 1 chỉ là ước lượng. **Số quyển CHUẨN nằm ở nhánh 2 (卷).**

---

## 2. NHÁNH 2 — chữ Hán (ĐÃ XONG)

**Nguồn**: `Đại Nam Thực Lục - 大南寔錄_full.txt` (233k dòng, toàn chữ Hán, KHÔNG song ngữ sẵn).
**Code**: package `han_extract/` (xem `han_extract/README.md`).

**Cấu trúc file Hán**: section `## 大南寔錄正編第N紀` → heading `# 卷NNN` (thân quyển). Chữ Hán
KHÔNG dấu câu, ngắt dòng theo cột ~11 chữ, chú giải trong `〈 … 〉`, mục không có dòng trống ngăn.

**Luồng C1→C2**:
- **C1 extract** — cắt các 卷 của tập (bỏ front matter 上諭/表/凡例/總目/職名, 列傳, kỷ khác).
- **C2 reflow** — nối dòng ngắt-cột thành text liên tục; **lọc footer** `大南寔錄...卷之XXX 〈止〉`
  và rác Wikisource `姊妹计划`; giữ `〈〉` inline; tách theo mốc **mùa+tháng** (季+月).

**Dải 卷 (CHÍNH XÁC, đã xác minh từ file Hán)**:
| Tập | Kỷ (紀) | Dải 卷 | Số quyển |
|-----|---------|--------|----------|
| 4 | 正編第二紀 (Minh Mệnh) | 卷117–176 | 60 |
| 5 | 正編第二紀 | 卷177–220 | 44 |
| 6 | 正編第三紀 (Thiệu Trị) | 卷1–72 | 72 |

**Output nhánh 2**: `optimized_output/han/han_vol{4,5,6}.json` (+ `.txt` dễ đọc)
```jsonc
{
  "metadata": { "title":"大南寔錄", "volume":4, "ky":2,
                "juan_range":[117,176], "n_juan":60, ... },
  "fascicles": [
    { "juan":117,
      "opening_date":{"lunar_year":"甲午","era":"明命","year":15,"season":"春","month":1},
      "n_groups":1,
      "groups":[ {"date_han":"春正月","text":"甲午明命十五年 〈 淸道光十四年 〉 春正月朔諭凡京官例得宴賚..."} ] }
  ]
}
```
Ý nghĩa `fascicles[]`:
- `juan`: **số quyển 卷 CHÍNH XÁC** (đây là nguồn chuẩn cho việc đánh số quyển).
- `opening_date`: niên đại mở quyển (can-chi/niên hiệu/năm/mùa/tháng) — **neo để căn với Việt**.
- `groups[]`: mỗi quyển ≈ 1 tháng → thường 1 group; `text` = chữ Hán đã reflow (**dòng Hán của output**).

---

## 3. Đối chiếu 2 nguồn (nền tảng cho C3)

**Đã kiểm chứng khớp** (卷117): Hán `甲午明命十五年...宴賚` ↔ Việt `Giáp Ngọ, năm Minh Mệnh thứ 15 [1834]...ban yến`. → Cùng nội dung, cùng thứ tự thời gian.

**Key để ghép**:
1. **Quyển**: `han.juan` (chuẩn) ↔ `content.fascicle` (xấp xỉ). Vì Việt lệch, nên dùng **thứ tự** +
   các mục `type:"fascicle_header"` bên Việt (đánh dấu mở quyển "ĐỀ NHỊ KỶ - QUYỂN CXVII") để
   khớp 1-1 theo thứ tự với `juan` bên Hán.
2. **Niên đại**: Hán `opening_date` ↔ Việt `date_marker` (cùng era/năm/tháng) — mốc căn chỉnh trong quyển.
3. **Thứ tự đọc**: cả 2 nguồn đều theo trình tự thời gian → align tuần tự trong mỗi quyển.

**Bonus**: Hán làm **ground truth** để sửa lỗi OCR/voting của Việt (vd 宴賚 xác nhận "ban yến", không phải "ban yên").

---

## 4. VIỆC C3 PHẢI LÀM (để ra output cuối)

### Đầu vào
- `optimized_output/final/content_vol{N}.json` (Việt)
- `optimized_output/han/han_vol{N}.json` (Hán)

### Các bước đề xuất
1. **C3.1 — Đồng bộ quyển**: ghép danh sách 卷 (Hán, theo `juan`) với các "khối quyển" bên Việt
   (cắt `content[]` tại các mục `type:"fascicle_header"`). Khớp 1-1 **theo thứ tự** (đừng dựa vào
   `fascicle` số vì xấp xỉ). Số quyển cuối lấy theo **`juan` của Hán**.
2. **C3.2 — Align mục trong từng quyển**: một quyển Hán (`groups[].text`, thô, chưa tách mục) vs
   nhiều `entry` Việt (đã tách). Cần cắt/khớp mục Hán↔Việt bằng:
   - **neo niên đại** (opening_date ↔ date_marker) làm mốc cứng;
   - **thứ tự** + **tỉ lệ độ dài** (kiểu Gale–Church) cho phần giữa các mốc;
   - (tuỳ chọn) **tên riêng / địa danh** Hán↔Việt làm neo phụ (人名/地名).
   Lưu ý: Hán chưa tách mục chi tiết (chỉ theo tháng) → C3 phải tự cắt mục Hán, hoặc align ở mức câu.
3. **C3.3 — Xuất song ngữ (C4)**: mỗi cặp mục → **dòng Hán** rồi **dòng Việt**, cách mục bằng dòng
   trống; mỗi quyển mở đầu bằng `# 卷NNN`. Ghi ra `optimized_output/bilingual/bilingual_vol{N}.txt`.
   Mẫu định dạng: `optimized_output/samples/sample_bilingual.txt`.

### Rủi ro / edge case cần xử lý
- **`fascicle` Việt xấp xỉ** → KHÔNG dùng làm khoá; dùng thứ tự + fascicle_header.
- **Lệch số mục** trong 1 quyển (OCR gộp/tách khác Hán) → align nhiều-nhiều; chỗ không chắc → cờ review.
- **Front matter** (tập 6): Việt có mục `fascicle:null`; Hán 第三紀 có 上諭/表/凡例 + 卷1 là **tiểu sử vua**
  (không có niên đại). Xử lý riêng phần đầu tập 6.
- **`needs_review:true` / `review_severity:"high"`** bên Việt → dùng Hán đối chiếu để sửa hoặc đánh dấu.
- **`〈 … 〉`** trong Hán ↔ **"(…)"** trong Việt (chú giải nội dòng) — cùng nội dung, có thể dùng làm neo.
- Việt đã **gộp mục qua trang** (`provenance.pages` nhiều trang) — 1 entry Việt có thể ứng 1 mục Hán dài.

### Đầu ra cuối cùng
```
optimized_output/bilingual/bilingual_vol{4,5,6}.txt
```
Định dạng: `# 卷NNN` + từng mục (dòng Hán / dòng Việt), cách nhau dòng trống. Xem `samples/sample_bilingual.txt`.

---

## 5. Cách chạy lại 2 nhánh (nếu cần sinh lại input)
```bash
# Nhánh 1 (Việt): B1-B3 rồi B4-B5, cho mỗi tập N=4,5,6
python -m ocr_vote.pipeline --paddle "PaddleOCR-VL-1.6/...tập N....pdf" --mineru "MinerU/...tập N..." --out "optimized_output/intermediate/voted_volN.jsonl"
python -m ocr_vote.finalize --voting "optimized_output/intermediate/voted_volN.jsonl" --out "optimized_output/final/content_volN.json" --volume N

# Nhánh 2 (Hán): cho mỗi tập N=4,5,6
python -m han_extract.pipeline --source "Đại Nam Thực Lục - 大南寔錄_full.txt" --volume N --out "optimized_output/han/han_volN.json"
```
Test: `python -m pytest ocr_vote/tests/ han_extract/tests/ -q` (31 test).

## 6. File tham chiếu
- `optimized_output/DESIGN.md` — thiết kế + lịch sử đầy đủ.
- `optimized_output/pipeline_diagram.png` — sơ đồ toàn luồng 2 nhánh.
- `optimized_output/final/content_vol{4,5,6}.json` — input Việt cho C3.
- `optimized_output/han/han_vol{4,5,6}.json` — input Hán cho C3.
- `optimized_output/samples/sample_bilingual.txt` — mẫu output cuối cần đạt.
- `ocr_vote/README.md`, `han_extract/README.md` — chi tiết 2 package.
