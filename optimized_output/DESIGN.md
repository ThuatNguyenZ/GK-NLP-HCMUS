# Plan tối ưu cấu trúc dữ liệu OCR - Đại Nam Thực Lục

> **Đính chính sau review (bản v1.1):** so với bản nháp đầu đã sửa các điểm sau
> 1. Sửa `voted_vol4.jsonl` bị **JSON hỏng** (phần tử mảng không hợp lệ) — nay 6/6 sample đều parse được.
> 2. Đổi `confidence` → **`layout_score`** vì đó là độ tin phát hiện layout, KHÔNG phải độ đúng chữ OCR.
> 3. Thêm **`bbox_norm` [0-1]**: bbox pixel của 2 engine khác hệ toạ độ, phải chuẩn hoá mới khớp được block (bước bị bỏ sót trước đây).
> 4. **Tách giai đoạn A (deterministic) và B (NLP)**; các trường date/alt_content... chuyển vào khối `enrichment` tuỳ chọn.
> 5. Bỏ **số liệu bịa** ("~30% trang lỗi", "70% thừa") — thay bằng "cần script quét đủ 1141 trang".
> 6. Hạ giọng kết luận "PaddleOCR vượt trội" — có bằng chứng thật cho thấy PaddleOCR sai ở trang bìa (LỰC/BỘN/định).
> 7. Thêm bàn luận **JSONL vs 1-file** cho 1141 trang.
>
> **Đính chính MinerU (v1.2):**
> 8. v1 và v2 chứa **thông tin y hệt** (181 block) → giữ **v2** (đúng dạng đích), bỏ v1 — trước đây chọn ngược.
> 9. **Giữ lại `layout.pdf` + `origin.pdf`** (cặp visualize khớp toạ độ, `layout.pdf` không tái tạo được) — trước đây xoá hết PDF là quá tay. MinerU chỉ còn bỏ 3 file thật thừa: v1, `middle.json`, `model.json`.
>
> **Chuyển sang mô hình VOTING (v2.0):**
> 10. Theo mục tiêu thật của người dùng (dùng NHIỀU engine rồi **voting** chọn kết quả): schema đổi từ "1 chính + 1 phụ" sang **`candidates[]` (mọi engine bình đẳng) + `voted_content`**. Mọi engine đổ vào cùng khuôn; thêm engine mới = thêm candidate rồi vote lại.
> 11. Đã kiểm chứng bằng số thật: sau chuẩn hoá, `bbox_norm` 2 engine **gần trùng khít** (title trang 1: lệch < 0.001) → align block bằng IoU khả thi. Xem `intermediate/voted_vol4.jsonl`.
>
> **Tách 2 tầng output (v2.1):**
> 12. Phân biệt **tầng trung gian** (đủ mọi thứ, vào pipeline) vs **tầng cuối content-only** (bỏ bìa/header/số trang + artifact, gộp qua trang). Thêm bước **B5** và `final/content_vol4.json`. Output cuối KHÔNG có trang bìa; dữ liệu trung gian thì có.

## 1. Tổng quan

Dự án OCR bộ sách lịch sử **"Đại Nam Thực Lục"** (tập 4, 5, 6 — mỗi tập ~1141 trang) bằng 2 engine:
- **MinerU** (hybrid_ocr mode)
- **PaddleOCR-VL-1.6**

Mục tiêu: Gộp, lọc, và chuẩn hóa output từ cả 2 engine thành **1 cấu trúc dữ liệu tối ưu duy nhất** để phục vụ downstream tasks (NLP, tìm kiếm, phân tích sử liệu).

---

## 2. Phân tích output hiện tại

### 2.1 MinerU — 7 file/batch (mỗi batch 24 trang)

Đã kiểm chứng: `content_list.json` (v1) và `content_list_v2.json` (v2) chứa **y hệt 181 block, cùng bbox, cùng text** — thông tin giống hệt, chỉ khác cách tổ chức. Giữ CẢ HAI mới là lãng phí; giữ đúng MỘT.

| File | Nội dung | Giữ/Bỏ |
|------|----------|---------|
| `*_content_list_v2.json` (147 KB) | Gom theo trang; `title/level`, `paragraph_content` | **GIỮ** — đã đúng dạng schema đích, giàu ngữ nghĩa hơn |
| `*_content_list.json` (v1, 109 KB) | Phẳng + `page_idx`; `text_level` | **Bỏ** — trùng 100% thông tin với v2 |
| `*_middle.json` (521 KB) | Intermediate: `preproc_blocks → lines → spans` | **Bỏ** — không dùng downstream |
| `*_model.json` (304 KB) | Raw model + `ocr_text` blocks rỗng (`text: ""`) | **Bỏ** — noise |
| `*_layout.pdf` (2.2 MB) | Overlay vị trí box lên bản render của MinerU | **GIỮ** — visualize/QA, KHÔNG tái tạo được nếu không chạy lại |
| `*_origin.pdf` (1.9 MB) | Bản MinerU render lại 24 trang (md5 KHÁC slice ở `split_pdf/`) | **GIỮ** — cặp visualize khớp với `layout.pdf` (cùng hệ toạ độ) |
| `images/` | Ảnh trích xuất | **GIỮ** — cần cho block type `image` |
| `*.md` (77 KB) | Markdown full text | Tuỳ chọn — nhỏ, dễ đọc, nhưng suy ra được từ v2 |

**Kết luận (đã đính chính)**: Ở MinerU chỉ nên bỏ **3 file thật sự thừa**: `content_list.json` (v1), `middle.json`, `model.json`. Giữ v2 + cặp PDF (`layout.pdf` + `origin.pdf`) + `images/` để phục vụ visualize và đối chiếu. Bản nháp trước xoá hết PDF là **quá tay** — `layout.pdf` không tái tạo được và `origin.pdf` là bản render khớp toạ độ với nó.

### 2.2 PaddleOCR-VL-1.6 — 1 JSON/trang

| Field | Nội dung | Giữ/Bỏ |
|-------|----------|---------|
| `parsing_res_list` | Blocks: `{block_label, block_content, block_bbox, block_order}` | **Giữ** (data chính) |
| `layout_det_res` | Blocks + `score`, `cls_id` | **Bỏ** — trùng ~100%, chỉ merge `score` |
| `block_polygon_points` | 4 góc hình chữ nhật = `block_bbox` | **Bỏ** — thừa |
| `model_settings` | Config giống nhau mọi file | **Bỏ** — lưu 1 lần |
| `input_path` | Đường dẫn gốc, lặp lại | **Bỏ** — lưu 1 lần |
| `page_count` | 1141, lặp lại | **Bỏ** — lưu 1 lần |
| `group_id` | = `block_id` trong các trang mẫu đã xem | **Bỏ** — chưa thấy khác nhau (cần xác nhận trên chế độ merge_layout_blocks) |

**Kết luận**: Mỗi file giảm đáng kể dung lượng sau khi loại bỏ trùng lặp (ước lượng, cần đo lại bằng script).

---

## 3. So sánh chất lượng OCR

### Cùng đoạn văn (trang 2, đoạn đầu):

| Cụm từ gốc | MinerU | PaddleOCR | Đúng |
|-------------|--------|-----------|------|
| "gia ơn" | "gia on" | "gia ơn" | PaddleOCR |
| "ban thưởng" | "ban thường" | "ban thưởng" | PaddleOCR |
| "triều hạ" | "triệu hạ" | "triều hạ" | PaddleOCR |
| "đợi Chỉ" | "đội Chí" | "đợi Chỉ" | PaddleOCR |
| "ban yến" | "ban yến" | "ban yên" | MinerU |
| "thắng trận" | "tháng trận" | "thắng trận" | PaddleOCR |

Và trên **trang 1** (bìa trong), PaddleOCR lại sai nhiều: "ĐẠI NAM THỰC **LỰC**" (đúng: LỤC), "TẬP **BỘN**" (đúng: BỐN), "Hiệu **định**" (đúng: đính), "QUỐC SỬ **QUẢN**" (đúng: QUÁN) — trong khi MinerU đọc đúng.

**Kết luận (thận trọng)**: Trên vài trang đã xem, PaddleOCR **thường tốt hơn** về dấu tiếng Việt ở phần thân bài, nhưng **không phải luôn đúng** (thua ở trang bìa). Đề xuất: PaddleOCR làm nguồn chính, MinerU làm đối chiếu, và **quét toàn bộ để có số liệu thật** trước khi chốt. Đây là nhận định từ mẫu nhỏ, chưa phải kết luận trên toàn tập.

---

## 4. Cấu trúc dữ liệu tối ưu đề xuất

### 4.1 Tổ chức file

**Hai TẦNG output** (khác nhau về mục đích):

| Tầng | Mục đích | Chứa gì | File mẫu |
|------|----------|---------|----------|
| **Trung gian** | Raw từ model → đưa vào pipeline xử lý | ĐỦ MỌI THỨ: trang bìa, header, số trang, bbox, `candidates[]`, `layout_score`, `vote_meta` | `intermediate/voted_vol{4,5,6}.jsonl` |
| **CUỐI** | Sản phẩm dùng downstream | **CHỈ NỘI DUNG**: text đã vote, đã gộp qua trang, + cấu trúc (quyển/tiêu đề/niên đại). BỎ trang bìa/header/số trang + mọi artifact pipeline | `final/content_vol{4,5,6}.json` |

```
optimized_output/
├── DESIGN.md                       ← File này (thiết kế + lịch sử)
├── HANDOFF.md                      ← Bàn giao nhánh 2 (đọc trước)
├── pipeline_diagram.png
├── final/
│   └── content_vol{4,5,6}.json     ← ★ OUTPUT CUỐI — chỉ nội dung (đã lọc + gộp)
├── intermediate/
│   └── voted_vol{4,5,6}.jsonl      ← Trung gian: voting (candidates[] + voted_content) (+ .meta.json)
└── samples/                              ← mẫu minh hoạ theo GIAI ĐOẠN (trang 2, dữ liệu thật)
    ├── sample_ocr_settings.json          ← INPUT: config 2 engine OCR
    ├── sample_normalized_paddleocr.json  ← B1: phiên bản OPTIMIZE riêng PaddleOCR
    ├── sample_normalized_mineru.json     ← B1: phiên bản OPTIMIZE riêng MinerU
    ├── sample_voted_merged.json          ← B2/B3: bản CHUNG (candidates[] + voted_content)
    ├── sample_han_extract.txt            ← C1/C2 (nhánh 2): mẫu Hán đã extract
    └── sample_bilingual.txt              ← C4: mẫu KẾT QUẢ CUỐI song ngữ Hán/Việt
```
> **Luồng:** engine thô → (B1 normalize → B2 align → B3 vote → B4 enrich) = tầng trung gian (`intermediate/`) → **lọc non-content + gộp qua trang** (B5) → tầng cuối (`final/content_vol{4,5,6}.json`).
> *(Script pipeline sẽ viết sau khi chốt schema.)*

### 4.2 Schema chính — mô hình VOTING đa engine

> Mục tiêu: nhiều engine (PaddleOCR, MinerU, + engine khác sau này) cùng đổ vào **một khuôn chung**; mỗi block giữ **tất cả các phương án** (`candidates`) rồi **voting** ra `voted_content`. Không engine nào là "chính" — tất cả bình đẳng, thêm engine mới chỉ là thêm 1 candidate rồi chạy lại voting.

```jsonc
{
  "metadata": {
    "title": "Đại Nam Thực Lục",
    "volume": 4,
    "total_pages": 1141,
    "sources": [                          // DANH SÁCH engine tham gia (mở rộng được)
      { "id": "paddleocr-vl-1.6", "role": "ocr" },
      { "id": "mineru-hybrid",    "role": "ocr" }
      // thêm engine thứ 3, 4... ở đây
    ],
    "reference_source": "paddleocr-vl-1.6",  // engine dùng làm mốc hình học/thứ tự đọc
    "vote_method": "char-majority",
    "schema_version": "2.0-voting"
  },
  "pages": [
    {
      "page_index": 2,
      "width": 998, "height": 1324,          // theo reference_source
      "page_type": "content",
      "fascicle": "CXVII",       // quyển 卷 (dùng từ tiếng Anh 'fascicle')
      "blocks": [
        {
          "block_id": "p2_b4",
          "type": "text",
          "order": 4,
          "bbox_norm": [0.120, 0.435, 0.878, 0.637],   // hình học tham chiếu [0-1]
          "is_continuation": false,

          "candidates": [                     // MỌI engine, cùng khuôn
            { "source": "paddleocr-vl-1.6", "content": "...gia ơn ban thưởng...",
              "bbox_norm": [0.120, 0.435, 0.878, 0.637], "layout_score": 0.93 },
            { "source": "mineru-hybrid",    "content": "...gia on ban thường...",
              "bbox_norm": [0.118, 0.430, 0.880, 0.640] }
            // { "source": "engine-3", "content": "..." }  // thêm sau
          ],

          "voted_content": "...gia ơn ban thưởng...",   // KẾT QUẢ voting
          "vote_meta": {
            "method": "char-majority",
            "n_sources": 2,
            "agreement": 0.94,              // độ đồng thuận trung bình giữa candidates
            "needs_review": true            // true khi bất đồng cao / hoà phiếu (2 engine)
          },

          "enrichment": {                    // GIAI ĐOẠN NLP, chạy TRÊN voted_content
            "date_marker": { "era": "Minh Mệnh", "year": 15, "western": 1834 }
          }
        }
      ]
    }
    // ... 1141 trang. Xem intermediate/voted_vol4.jsonl.
  ]
}
```

### 4.3 Block types thống nhất

| Unified Type | MinerU gốc | PaddleOCR gốc | Mô tả |
|-------------|------------|----------------|--------|
| `title` | `text` + `text_level: 1` | `doc_title` | Tiêu đề chính |
| `subtitle` | `text` + `text_level: 2` | `paragraph_title` | Tiêu đề phụ |
| `text` | `text` | `text` | Văn bản nội dung |
| `header` | `header` | `header` | Header trang (running header) |
| `page_number` | — | `number` | Số trang in |
| `footnote` | — | `footnote` | Chú thích cuối trang |
| `image` | `image` | `image` | Hình ảnh |

---

## 5. Pipeline voting (4 bước)

```
    [engine 1]  [engine 2]  [engine N]      ← output thô mỗi engine
         │           │           │
         ▼           ▼           ▼
   ┌─────────────────────────────────┐
   │ B1. NORMALIZE (mỗi engine riêng) │  → cùng khuôn block {type, content, bbox_norm}
   └─────────────────────────────────┘
                    │
                    ▼
   ┌─────────────────────────────────┐
   │ B2. ALIGN block giữa các engine  │  → gom thành candidates[] cho mỗi block
   └─────────────────────────────────┘
                    │
                    ▼
   ┌─────────────────────────────────┐
   │ B3. VOTE  → voted_content        │  → chọn kết quả tốt nhất
   └─────────────────────────────────┘
                    │
                    ▼
   ┌─────────────────────────────────┐
   │ B4. ENRICH (NLP, tuỳ chọn)       │  → date_marker... trên voted_content
   └─────────────────────────────────┘
```

### B1 — Normalize từng engine (deterministic)
Chuyển output thô mỗi engine về cùng khuôn `{type, content, bbox_norm}`.
- **Chuẩn hoá toạ độ**: bbox pixel các engine **KHÔNG cùng hệ** (vd dòng "NHÀ XUẤT BẢN": MinerU `[363,898,715,926]` vs PaddleOCR `[344,1207,673,1245]`). Quy hết về `bbox_norm = bbox/(width,height)` ∈ [0-1] — đây là **key để căn block** ở B2.
- **`layout_score`**: lấy `score` từ PaddleOCR `layout_det_res` — là độ tin PHÁT HIỆN LAYOUT, **KHÔNG** phải độ đúng chữ. Không gọi là "confidence".
- Thống nhất block `type` (bảng 4.3).

### B2 — Align block giữa các engine ⚠️ BƯỚC KHÓ NHẤT
Ghép các block cùng vị trí từ N engine thành 1 block có `candidates[]`.
- Khớp bằng **IoU của `bbox_norm`** (+ thứ tự đọc) ≥ ngưỡng.
- **Rủi ro:** các engine **cắt block khác nhau** (engine A gộp 2 đoạn mà engine B tách đôi) → không phải lúc nào cũng 1:1. Khi lệch, hoặc tách/gộp lại cho khớp, hoặc đánh dấu `needs_review`.
- Chọn 1 engine làm **`reference_source`** (đề xuất PaddleOCR) để lấy hình học + thứ tự đọc mốc.

### B3 — Vote → `voted_content`
- **Char-level (khuyến nghị, kiểu ROVER):** căn chỉnh các chuỗi candidate rồi bỏ phiếu **theo từng ký tự**. Ví dụ THẬT ở page 2 (xem `voted_vol4.jsonl`): PaddleOCR đúng "mồng/ơn/thưởng" nhưng sai "yên"; MinerU đúng "yến" nhưng sai "mống/on/thường". Vote theo ký tự **ghép được phần đúng của cả hai** → text tốt hơn MỌI engine đơn lẻ. Đây là lý do voting đáng làm.
- **Block-level (đơn giản):** chọn nguyên văn block của engine "thắng" — thô, phí tín hiệu.
- ⚠️ **Cần ≥ 3 engine** thì voting mới thực sự phá được thế hoà. Với 2 engine chỉ **phát hiện bất đồng** chứ chưa bỏ phiếu được → set `needs_review: true` (hoặc dùng engine tie-breaker).
- Lưu **mọi candidate** để thêm engine mới là chạy lại được, không mất dữ liệu.

### B4 — Enrich bằng NLP (tuỳ chọn, chạy trên `voted_content`)
`date_marker`, `fascicle` (quyển), `page_type`... — dễ sai, tách riêng trong `enrichment`.

### B5 — Xuất OUTPUT CUỐI (content-only) → `final/content_vol4.json`
Từ dữ liệu trung gian, tạo sản phẩm cuối **chỉ tập trung nội dung**:
- **Lọc bỏ:** trang `cover/blank`, block `header`, `page_number`; và mọi artifact pipeline (`bbox`, `bbox_norm`, `candidates`, `layout_score`, `vote_meta`).
- **Gộp qua trang:** nối các block `is_continuation` thành 1 đơn vị nội dung hoàn chỉnh (vd block cuối trang 2 + đầu trang 3 → 1 mục). `provenance.pages` giữ nguồn để truy vết.
- **Giữ:** `voted_content` (đổi tên `text`), cấu trúc nội dung (`fascicle` = quyển, tiêu đề/`title`/`subtitle`, `entry`), `date_marker`.
- **Footnote:** giữ nhưng đánh dấu (chú giải sử liệu) — *cần bạn xác nhận có coi là nội dung không*.
- Danh sách phẳng theo thứ tự đọc toàn tập, KHÔNG phân mảnh theo trang.

---

## 6. Lưu trữ: 1 file JSON vs JSONL

| Phương án | Ưu | Nhược |
|-----------|-----|-------|
| **1 file JSON/tập** | Đơn giản, tự chứa | 1141 trang ~ chục MB, phải load hết vào RAM mới đọc được |
| **JSONL (1 trang/dòng)** | Đọc/xử lý theo luồng, truy cập từng trang không cần load cả tập | Không phải 1 object JSON hợp lệ toàn cục (cần đọc theo dòng) |

**Khuyến nghị:** JSONL cho pipeline xử lý; xuất kèm 1 file metadata nhỏ. File mẫu `voted_vol4.jsonl` minh hoạ schema, không bắt buộc là dạng lưu cuối.

---

## 7. Thống kê cải thiện

| Metric | Trước | Sau |
|--------|-------|-----|
| Tổng file/tập (MinerU) | ~336 (7 × 48 batch) | gộp còn 1 nguồn |
| Tổng file/tập (PaddleOCR) | 1141 | gộp còn 1 nguồn |
| Dữ liệu trùng lặp | cao | ~0% |
| `layout_score` | Ẩn trong `layout_det_res` | Gắn vào mỗi block (đúng ngữ nghĩa) |
| Toạ độ khớp 2 engine | Không thể (khác hệ) | `bbox_norm` [0-1] |
| Cross-page tracking | Không có | `is_continuation` |
| NLP enrichment | Không có | Khối `enrichment` tách riêng, tuỳ chọn |

> Các con số "70% thừa", "~30% trang lỗi"... trong bản nháp đầu là **ước lượng chưa kiểm chứng** (chỉ xem 1-2 trang). Số thật chỉ có sau khi script chạy đủ 1141 trang.

---

## 8. PHASE C — Song ngữ hoá Hán ↔ Việt (KẾT QUẢ CUỐI CÙNG)

### Bối cảnh nguồn Hán
File `Đại Nam Thực Lục - 大南寔錄_full.txt` (233.493 dòng) là **toàn văn chữ Hán** của 大南寔錄 (chỉ 4 dòng có tiếng Việt là chú thích chữ Nôm). KHÔNG phải file song ngữ — bản song ngữ là **thứ ta phải TẠO RA** bằng cách ghép: **Hán (từ file này) + Việt (từ OCR `final/content_vol4.json`)**.

Cấu trúc file Hán (đã kiểm chứng):
- Section lớn `## `: `前編`, `正編第一紀`…`第七紀`, `列傳`… → **tập 4/5/6 nằm trong `## 大南寔錄正編第二紀`** (卷1–220, dòng 7315–107115).
- Trong mỗi 紀: heading `# 卷NNN` (3 chữ số). **Tập 4 (bản Việt) bắt đầu từ `# 卷117`** (dòng 50067) — khớp CHÍNH XÁC với OCR "QUYỂN CXVII".
- Thân quyển: chữ Hán **không dấu câu**, bị **ngắt dòng theo cột ~11 chữ** (format bản khắc gốc), chú giải kẹp trong `〈 … 〉`. Các mục nối tiếp nhau **không có dòng trống** ngăn cách.

Bằng chứng khớp (卷117, mục 1): `甲午明命十五年〈淸道光十四年〉春正月朔諭凡京官例得**宴賚**…` ↔ OCR "Giáp Ngọ Minh Mệnh 15… được **ban yến**…". → **Hán làm GROUND TRUTH**: 宴賚 xác nhận "ban yến" đúng (MinerU), "ban yên" sai (PaddleOCR) — có thể dùng để quyết voting ở B3.

### Các bước Phase C

**C1 — Extract Hán tập 4/5/6 → 3 file** (bỏ phần ngoài phạm vi)
- Cắt theo **dải 卷** trong `正編第二紀`. Tập 4 bắt đầu `卷117`; ranh giới mỗi tập lấy từ **quyển-markers trong OCR** (mỗi tập bản Việt phủ một dải quyển).
- BỎ: `目錄/總目`, `表`, `凡例`, `職名`, `列傳`, và các 紀 khác.
- ⚠️ Cần bảng map tập→dải quyển (vd tập4 = 卷117–卷???). Chưa có; suy ra từ OCR.

**C2 — Reflow + tách mục Hán**
- Nối các dòng ngắt-cột ~11 chữ thành text mục liên tục. Tách/giữ chú giải `〈 〉` (đề xuất tách ra field riêng `interlinear`).
- Tách thành từng **mục** (entry). Khó vì không có ranh giới tường minh → dùng mốc niên đại (干支+年號) + tên riêng làm neo.

**C3 — Align mục Hán ↔ mục Việt** ⚠️ BƯỚC KHÓ NHẤT
- Đồng bộ theo **quyển trước** (cả 2 nguồn đều có mốc quyển), rồi trong mỗi quyển align mục theo **thứ tự + neo niên đại + tỉ lệ độ dài** (kiểu Gale–Church có neo).
- Đã kiểm chứng: mục 1–4 của 卷117 khớp đúng thứ tự Hán↔Việt (kể cả mục gộp qua trang "賞承天…九十九站" ↔ "Thưởng tiền gạo… 99 trạm"). Khả thi.
- Rủi ro: số mục Hán/Việt trong 1 quyển lệch nhau → cờ `needs_review`.

**C4 — Xuất song ngữ (KẾT QUẢ CUỐI)**
- Mỗi mục: **dòng 1 = Hán, dòng 2 = Việt** (voted_content), cách mục bằng dòng trống.
- 3 file: `bilingual_vol4.txt`, `bilingual_vol5.txt`, `bilingual_vol6.txt`.
- Mẫu: `samples/sample_han_extract.txt` (đầu ra C1/C2) và `samples/sample_bilingual.txt` (đầu ra C4).

### Luồng tổng thể
```
OCR nhiều engine ─(B1..B5)─► final_content (Việt, đã vote)  ┐
                                                            ├─(C3 align)─► bilingual_volN.txt
大南寔錄_full.txt ─(C1 extract 卷117+ )─► Hán tập 4/5/6 ─(C2)┘        (Hán / Việt)
```
