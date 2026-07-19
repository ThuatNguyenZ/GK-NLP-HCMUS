# validation \- C3 ghép song ngữ Hán ↔ Việt (đã tách câu \+ dóng hàng)

Ghép `han_vol{N}.json` (nhánh Hán, `han_extract/` \- 卷 CHUẨN) với `content_vol{N}.json` (nhánh Việt, `ocr_vote/` \- `fascicle` chỉ là ước lượng OCR, có thể lệch ±1-2) thành ngữ liệu song ngữ **mức câu**. Chia 2 stage rõ ràng: **Stage 1** chỉ đối chiếu/kiểm định (đọc-only, không sửa dữ liệu), **Stage 2** mới thực sự **tách câu \+ cắt đoạn \+ ghép cặp** rồi xuất output theo chuẩn thầy.

**Output cuối theo yêu cầu (mỗi tác phẩm 3 file, đặt theo `[matacpham]`):**
- `[matacpham]_raw.txt`   \- OCR thô (bản voted) phía Việt.
- `[matacpham]_parallel.tsv`  \- `pair_id\than_sentence\tviet_sentence` (đúng 3 cột).
- `[matacpham]_parallel.xlsx` \- bản Excel \+ cột phụ trợ rà soát (`juan`, `alignment_method`, `needs_review`).

**Tách câu \+ dóng hàng theo NEO:** chữ Hán KHÔNG có dấu câu → tách câu **phía Việt** (`sentence_split.py`, rule-based, tách theo `. ! ? …`; `;` là dấu liệt kê trong-câu KHÔNG tách; bảo vệ `[...]` / `(...)` / `〈…〉`, số thập phân, không cắt sau `:`; hút dấu đóng cuối `!".`; bỏ qua marker số `1.`). Cắt Hán theo tỷ lệ thuần bị **"trôi"** (tỷ lệ Hán:Việt dao động 4x–9x). Nên dùng **neo âm Hán-Việt** (`anchor.py` \+ `hanviet.py`): dò tên riêng/cụm từ phiên âm khớp mờ ở cả hai phía (vd 張明講 ↔ "Trương Minh Giảng") làm mốc cố định, nội suy tuyến tính từng-khúc giữa các neo → chặn trôi. Câu nào KHÔNG có neo trong khoảng Hán của nó (`alignment_method="interpolated"`) được đánh `needs_review`.

## 1\. Yêu cầu

- Python 3.11+ (thư viện chuẩn cho Stage 1 \+ tách câu). `pytest` để chạy test.  
- `openpyxl` (bắt buộc \- ghi `_parallel.xlsx`): `pip install openpyxl`.  
- `cihai` (bắt buộc \- bảng âm Hán-Việt Unihan để tạo neo): `pip install cihai`. Lần đầu tự tải/bootstrap dữ liệu Unihan (cần mạng 1 lần, sau đó cache offline). Thiếu cihai → tự suy biến về cắt-theo-tỷ-lệ (kém hơn).  
- `pypdf` (chỉ cho `benchmark_sugia.py`, không cần cho pipeline chính).  
- Chạy từ thư mục gốc dự án (`pipeline_silver2gold/`).

## 2\. Stage 1 \- `report.py` (đối chiếu, không sửa dữ liệu)

python \-m validation.report \\

  \--han optimized\_output/han/han\_vol4.json \\

  \--viet optimized\_output/final/content\_vol4.json \\

  \--out validation/report\_vol4.json

Khớp mỗi 卷 (Hán, chuẩn) với 1 khối entry Việt liên tục, theo thứ tự xuất hiện \- KHÔNG dùng số `fascicle` OCR để so khớp. Thuật toán (`fascicle_match.py`):

1. Lọc `fascicle_header` giả (dòng Mục lục, số La Mã đọc lùi do OCR) \- chỉ nhận header có đúng 1 match ở đầu dòng, số tăng dần, trong dải 卷 của tập.  
2. Cắt khối Việt theo **điểm chuyển giá trị `fascicle`** (không phải giá trị tuyệt đối) \- bám sát ranh giới 卷 hơn nhiều so với chỉ dựa vào header (vd tập 6: 74 khối vs 45 header, so với 72 quyển thật).  
3. Chia tập thành các đoạn xen nhau giữa 2 header hợp lệ liên tiếp; đoạn có anchor ở 2 đầu → khớp 1-1 (`match_method="header-anchor"`); đoạn giữa 2 anchor (hoặc đầu/cuối tập không có anchor) → chia theo **tỷ lệ độ dài ký tự Hán tích lũy** (`match_method="ratio-split"`, độ tin cậy thấp hơn).

`build_report` cắt bỏ phần "BẰNG/BẢNG SÁCH DẪN" (mục lục tên riêng \+ thông tin NXB ở cuối mỗi tập, `_drop_back_matter`) trước khi khớp \- phần này vẫn mang giá trị `fascicle` của quyển cuối tập nên nếu để lẫn, `ratio-split` sẽ gán nhầm hàng nghìn ký tự mục lục vào quyển cuối (phát hiện qua `han_integrity`, xem mục 4).

Output `report_vol{N}.json`: danh sách khối đã khớp \+ `ratio` (Việt/Hán), `n_groups`, cờ cảnh báo (`ratio_outlier`, `no_ratio`, `multi_group`, `low_confidence_match`). Không tính lại ở Stage 2 \- Stage 2 dùng lại report này.

## 3\. Stage 2 \- `pipeline.py` (tách câu \+ cắt đoạn \+ ghép cặp \+ xuất)

python \-m validation.pipeline \\

  \--han optimized\_output/han/han\_vol4.json \\

  \--viet optimized\_output/final/content\_vol4.json \\

  \--matacpham DNTL04 \\

  \--out-report validation/report\_vol4.json \\

  \--out-dir optimized\_output/parallel

Sinh 3 file `DNTL04_raw.txt` / `DNTL04_parallel.tsv` / `DNTL04_parallel.xlsx` trong `--out-dir` (mặc định `optimized_output/parallel`). Thêm `--out-bilingual <path>` (tùy chọn) nếu vẫn muốn `bilingual_vol{N}.txt` cũ.

Chạy report (Stage 1\) rồi với mỗi khối đã khớp:

1. Nếu 卷 có nhiều `groups` (span nhiều tháng): tìm mốc "mùa X, tháng Y" trong text Việt (`season_anchor.py`, song song `_SEASON_MONTH_RE` bên Hán) để chia khối Việt thành đoạn con khớp theo thứ tự với từng `group` Hán.  
2. **Tách câu** từng entry Việt (`sentence_split.py`), gom phẳng thành danh sách câu của group.  
3. **Tạo neo** (`anchor.py`): (a) TÊN RIÊNG — dò cụm ≥2 âm Hán-Việt khớp mờ ở cả hai phía; (b) CON SỐ — số Hán cổ (十百千…, parse 二十七→27) ghép số Ả Rập Việt cùng giá trị (≥10), bồi neo ở các quyển hành chính nhiều số mà ít tên riêng. Lọc neo chéo bằng LIS. Cắt Hán tại các mốc câu **nội suy tuyến tính từng-khúc qua neo** (`_cut_han_by_anchors`), câu Hán-rỗng gộp vào cặp liền kề \- không cắt giữa `〈 … 〉`. Tổng độ dài Hán mỗi group được bảo toàn.  
4. Ghép `(han_segment, viet_sentence)` → `EntryPair` (mức câu), gắn `pair_id` (`{matacpham}-{NNNN}`, tuần tự theo 卷 tăng dần), `alignment_method` (`anchor-hv` nếu có neo trong khoảng / `interpolated` nếu không) và `needs_review`.

Ngoài ra ghi `[matacpham]_raw.txt` (toàn văn OCR Việt) và tùy chọn `bilingual_vol{N}.txt` (mỗi 卷 mở `# 卷NNN`, mỗi cặp 2 dòng Hán/Việt). Front matter Việt không có Hán tương ứng (tập 6\) ghi riêng đầu file bilingual.

## 4\. `benchmark_sugia.py` \- đo song song 2 hướng (độc lập, không vào pipeline)

Chạy Stage 1+2 thật (`pipeline.run`, cùng đường Hán↔Việt như `bilingual_vol{N}.txt`) rồi đo song song 2 phía cho cùng quyển mẫu:

- **(a) `han_integrity`** \- độ dài Hán (`EntryPair.han_text`) đã cắt ở Stage 2 có đúng bằng độ dài Hán gốc (`han_fascicle["groups"]`) không. Tự-nhất-quán nội bộ, không cần ground truth ngoài \- lệch ở đây nghĩa là bug cắt mất/thừa ký tự (đã từng phát hiện 2 bug thật qua kiểm tra này, xem "Bug đã phát hiện & sửa" dưới).  
- **(b) ranh giới Việt vs sugia.vn** \- dùng bản dịch `sugia.vn` (`bronze/sugia.vn - pdf with text/*.pdf`, text layer sạch, không lỗi OCR) làm ground truth, đo ranh giới entry Việt trong output pipeline thật có khớp ranh giới đoạn văn thật không.

Cả 2 chỉ để hình dung output Việt cuối cùng của pipeline tốt tới đâu.

python \-m validation.benchmark\_sugia \\

  \--han optimized\_output/han/han\_vol4.json \\

  \--viet optimized\_output/final/content\_vol4.json \\

  \--out validation/benchmark\_sugia/validation\_vol4.json

- Tìm heading "...kỷ \- Quyển \<La Mã\>" trong text layer PDF (số La Mã tăng dần liên tục \- sạch hơn `enrich.is_fascicle_header` nên không cần lọc dòng Mục lục).  
- So ranh giới `ours` (từ `viet_text` các `EntryPair` thật, KHÔNG lấy trực tiếp từ report Stage 1\) với ranh giới đoạn văn thật (ngắt theo dòng trống trong PDF) theo **thứ hạng** (rank-matched), không phải "gần nhất trong toàn bộ danh sách"  
  - vì ranh giới thật rất dày đặc, so "gần nhất" luôn cho \~100% dù `ours` ngẫu nhiên (đã kiểm chứng bằng control). So theo thứ hạng mới phân biệt được tốt/xấu.  
- `--juans`: danh sách 卷 mẫu (mặc định `DEFAULT_SAMPLES` trong file \- trộn cả `header-anchor` và `ratio-split` mỗi tập).  
- `--out`: ghi kết quả (per-quyển: `han_chars_expected/actual/match`, `n_ours`, `n_truth`, `mean_abs_error`, `pct_within_tol`) ra file JSON \- tiện lưu/so sánh giữa các lần chạy, vẫn chỉ là số liệu tham khảo, không phải output chính thức.

### Bug đã phát hiện & sửa qua `han_integrity`

- **`season_anchor.find_season_month` head quá nhỏ**: mốc "mùa X, tháng Y" đôi khi nằm sau 1 chú thích niên hiệu chéo (vd "...(Thanh, Đạo Quang năm thứ 15), mùa xuân...") nên vượt quá `head=60` mặc định → `split_entries_by_group` không tìm thấy ranh giới, tạo 1 group rỗng → `align_juan` bỏ luôn cả group Hán đó (mất hẳn 1 group, tập 4 quyển 141 mất 4510/11141 ký tự ≈ 40%). Đã sửa: `head=100`.  
- **Mục lục cuối tập lẫn vào quyển cuối**: phần "BẰNG/BẢNG SÁCH DẪN" (mục lục tên riêng \+ thông tin NXB) vẫn mang `fascicle` của quyển cuối tập nên `ratio-split` gán nhầm cả nghìn entry mục lục vào quyển cuối (tập 5 quyển 220: 1035 entry, phần lớn là mục lục). Đã sửa: `report.build_report` cắt bỏ phần này trước khi khớp (`_drop_back_matter`).  
- Còn 2 quyển tập 6 (9, 69\) vẫn lệch Hán nhẹ ở group thứ 2 (multi-month) \- mốc mùa+tháng của group đó xuất hiện GIỮA câu (dạng dự báo trước ngày lễ) thay vì mở đầu 1 entry sạch, nên `season_anchor` không bắt được. Đây là hạn chế đã biết của cách khớp mốc-đầu-entry, không phải bug `head` \- chưa sửa, ghi nhận lại đây.

## 5\. Giải thích các chỉ số output

### `report_vol{N}.json` (Stage 1, mỗi phần tử `matches[]` \= 1 quyển)

- `han_chars` / `viet_chars`: tổng số ký tự Hán / Việt của quyển đó (Việt tính trên khối entry đã khớp, Hán tính trên `groups[].text` gốc).  
- `ratio` \= `viet_chars / han_chars` \- dùng để phát hiện outlier (số liệu tham khảo, KHÔNG dùng để cắt đoạn ở Stage 1, chỉ Stage 2 mới cắt).  
- `match_method`: `"header-anchor"` (quyển có `fascicle_header` hợp lệ ở đầu và cuối khối \- độ tin cậy cao) hoặc `"ratio-split"` (không có anchor, khối được chia theo tỷ lệ độ dài Hán tích lũy \- độ tin cậy thấp hơn).  
- `n_groups`: số `groups` bên Hán (\>1 nghĩa là quyển này span nhiều tháng, Stage 2 phải chia khối Việt thành nhiều đoạn con theo `season_anchor.py`).  
- `flags`: cờ cảnh báo, không chặn pipeline \- `ratio_outlier` (ratio lệch \> 2 độ lệch chuẩn so với trung vị tập), `no_ratio` (không tính được ratio, thường vì `han_chars=0`), `multi_group` (= `n_groups>1`, nhắc cần xem lại season\_anchor có chia đúng), `low_confidence_match` (= `match_method="ratio-split"`).

### Thống kê in ra khi chạy `pipeline.py` (Stage 2\)

- `Cặp câu song ngữ: N (A có neo, B nội suy)`: tổng số `EntryPair` (mức câu); `có neo` (`alignment_method="anchor-hv"`) \= câu có ít nhất 1 neo âm Hán-Việt trong khoảng Hán của nó (tin cậy cao); `nội suy` (`interpolated`) \= câu nằm giữa 2 neo, vị trí suy ra bằng nội suy (tin cậy thấp hơn, được đánh `needs_review`).  
- `needs_review=N`: số cặp bị đánh dấu cần xem lại thủ công \- kế thừa từ `match_method="ratio-split"` của quyển, hoặc từ cờ report Stage 1 của entry đó.

### `benchmark_sugia.py` \- output mỗi quyển mẫu

- `han_chars_expected` / `han_chars_actual`: tổng ký tự Hán gốc (từ `han_fascicle["groups"]`) vs tổng ký tự Hán đã cắt vào các `EntryPair` của quyển đó. `han_chars_match = (expected == actual)` \- `False` nghĩa là Stage 2 đã làm mất hoặc thừa ký tự Hán khi cắt (bug cắt đoạn, không liên quan gì đến ground truth sugia.vn \- đây là tự-kiểm-tra nội bộ).  
- `n_ours` / `n_truth`: số ranh giới đoạn Việt của pipeline (`n_ours`, suy ra từ độ dài từng `EntryPair.viet_text`) so với số ranh giới đoạn văn thật lấy từ PDF sugia.vn (`n_truth`). Hai số này thường khác nhau (số entry Việt của pipeline khác số đoạn văn thật) \- không phải lỗi, chỉ là 2 cách chia đoạn khác nhau đang được so bằng vị trí tỷ lệ (0..1 trong quyển), không so theo số lượng.  
- `mean_abs_error`: sai số vị trí trung bình (tính theo tỷ lệ độ dài quyển, 0..1) giữa mỗi ranh giới `ours[i]` và ranh giới thật cùng thứ hạng `truth[round(i*scale)]`. Ví dụ `0.024` \= ranh giới trung bình lệch \~2.4% độ dài quyển so với vị trí thật.  
- `pct_within_tol`: tỷ lệ ranh giới `ours` nằm trong sai số `tol` (mặc định 3% độ dài quyển) so với ranh giới thật cùng thứ hạng \- số này càng cao nghĩa là Stage 2 cắt đúng vị trí đoạn văn Việt càng tốt. Đây là con số chính để đánh giá "output Việt cuối cùng có khớp bản dịch tốt hay không".  
- `match_method`: lặp lại từ report Stage 1 của quyển đó \- dùng để so sánh chất lượng giữa 2 nhóm (thường `header-anchor` cho `pct_within_tol` cao hơn `ratio-split` rõ rệt, xem số liệu mẫu ở mục 4).  
- `skipped`: có khi quyển mẫu không có heading trong PDF sugia.vn (không tìm được trang bắt đầu) \- quyển đó bị bỏ qua, không có các chỉ số ranh giới trên (vẫn có `han_chars_*` vì phần đó không cần PDF).

## 6\. Test

python \-m pytest validation/tests/ \-q

Unit (lọc header giả, chia tỷ lệ, mốc mùa-tháng, so ranh giới) \+ golden test (cần `optimized_output/han` \+ `optimized_output/final` thật, tự skip nếu thiếu).

## 7\. Module

schema.py           \# dataclasses: FascicleMatch, VolumeReport, EntryPair

fascicle\_match.py   \# Stage 1: khớp 卷 (Hán) \<-\> khối entry (Việt)

report.py           \# Stage 1 CLI \-\> report\_vol{N}.json

season\_anchor.py     \# Stage 2: mốc mùa+tháng Việt (song song reflow.py bên Hán)

sentence\_split.py    \# Stage 2: tách câu tiếng Việt (rule-based, bảo vệ ngoặc/số thập phân)

hanviet.py           \# Stage 2: âm Hán-Việt từng chữ (cihai/Unihan \+ fallback \+ fold ASCII)

anchor.py            \# Stage 2: tạo neo (tên riêng âm HV + con số, LIS) \+ nội suy Hán↔Việt

align.py             \# Stage 2: tách câu \+ cắt Hán theo NEO \-\> EntryPair (mức câu)

export.py            \# Stage 2: ghi raw.txt / parallel.tsv / parallel.xlsx (\+ bilingual.txt)

pipeline.py          \# CLI: report \-\> tách câu/align \-\> xuất 3 file [matacpham]\_\*, cho 1 tập

benchmark\_sugia.py   \# Độc lập: benchmark ranh giới bằng ground truth sugia.vn

tests/  
