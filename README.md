# Mạng đồng xuất hiện nguyên liệu trong công thức Việt Nam

Bài nộp học phần **Phân tích mạng xã hội** (giảng viên hướng dẫn: TS. Phạm Nguyễn Huy Phương).  
Học viên: **Hoàng Anh Trúc** – MSHV `1001260029` – Lớp `CH10CNTTUD01`.

Dữ liệu thu thập từ Cookpad Việt Nam, chỉ dùng cho mục đích học tập. Ứng dụng không phải sản phẩm chính thức của Cookpad.

- **Ứng dụng demo:** https://sna-cookpad-app-hat.streamlit.app/
- **Mã nguồn ứng dụng (riêng):** https://github.com/TrucHoangAnh/sna-cookpad-app

---

## Tóm tắt kết quả

- **Dữ liệu:** 4.000 công thức thô (28.483 dòng nguyên liệu thô) → sau làm sạch còn **3.872 công thức**, **32.318 dòng nguyên liệu (record)**, **6.446 nguyên liệu khác nhau**.
- **Mạng lõi (phân tích chính):** **652 nút**, **5.697 cạnh** (nguyên liệu xuất hiện ≥ 5 công thức, cặp đồng xuất hiện ≥ 3 công thức và `NPMI > 0`), 1 thành phần liên thông, đường đi trung bình `2,26`, đường kính `5`, **10 cộng đồng Louvain** (`modularity = 0,3838`).
- **Mạng đầy đủ (bổ sung, mô tả quy mô):** **6.446 nút**, **78.601 cạnh**, 24 thành phần liên thông (thành phần lớn nhất 6.356 nút), đường đi trung bình `2,54`, đường kính `5`. Chỉ dùng để mô tả quy mô, không phân tích cộng đồng vì 73,0% nút chỉ xuất hiện trong 1 công thức và 84,8% cạnh chỉ có 1 công thức chung.

---

## Tiền xử lý dữ liệu

Dữ liệu thô từ Cookpad gồm 12 trường; đề tài chỉ giữ 3 trường (`ingredients`, `url`, `name`) và loại 9 trường còn lại (rỗng, trùng 1 giá trị, thiếu nhiều hoặc chứa tên tác giả). Tệp `cookpad_data/recipes.jsonl` trên GitHub đã loại bỏ trường tên tác giả.

### Quy trình 6 bước làm sạch (`clean_ingredients.py` + `aliases.csv`)

1. Bỏ các dòng tiêu đề mục (ví dụ: `"Phần nước chấm:"`).
2. Chuẩn hóa Unicode về dạng NFC, chuyển chữ thường, bỏ nội dung trong ngoặc.
3. Tách số lượng, đơn vị đo và tên nguyên liệu.
4. Tách dòng chứa nhiều nguyên liệu theo dấu `,`, `;`, `+`, `"và"`, `"với"` (với `"hoặc"` chỉ giữ lựa chọn đầu).
5. Bỏ các từ mô tả cách sơ chế.
6. Gộp biến thể tên theo từ điển (`aliases.csv`), loại nguyên liệu trùng trong cùng công thức và loại công thức còn dưới 3 nguyên liệu.

### Bảng đối chiếu số liệu từng bước

| Bước | Nội dung | Thay đổi | Còn lại |
|---|---|---:|---:|
| — | Dòng nguyên liệu thô (4.000 công thức) | — | 28.483 |
| B1 | Bỏ dòng tiêu đề mục | −69 | 28.414 |
| B2 | Dòng không tách được tên | −85 | 28.329 |
| B3 | Tách dòng gộp nhiều nguyên liệu | +4.603 | 32.932 |
| B4 | Loại trùng trong cùng công thức | −385 | 32.547 |
| B5 | Dòng thuộc 123 công thức bị loại (< 3 nguyên liệu; thêm 5 công thức rỗng) | −229 | **32.318** |

- **Kết quả sau làm sạch:** `3.872` công thức, `32.318` record, `6.446` tên nguyên liệu khác nhau (chi tiết nhật ký ở `MaNguon_va_DuLieu/cookpad_data/clean_v5/cleaning_log.json`).

---

## Cấu trúc thư mục

| Thư mục | Nội dung |
|---|---|
| `BaoCao/` | Báo cáo đề tài đầy đủ (`.docx`, `.pdf`), báo cáo dạng bài báo 2 cột (`.docx`) |
| `BaoCao_HTML/` | Trang kết quả tự chứa hình ảnh `BaoCao_KetQua_SNA_HOANGANHTRUC.html` (tải về mở bằng trình duyệt) |
| `Slide/` | Bài trình bày `bai_trinh_bay_SNA.pptx` (21 slide) |
| `MaNguon_va_DuLieu/` | Mã nguồn Python, dữ liệu thô/sạch, mạng lõi & mạng đầy đủ, kết quả phân tích và tệp Gephi |

Trong `MaNguon_va_DuLieu/`: `crawl_cookpad.py`, `clean_ingredients.py`, `aliases.csv`, `build_graph.py`, `analyze_graph.py`, `analyze_full_network.py`, `make_report.py`, `app.py`, `sna_core.py`, `requirements.txt`. Dữ liệu nằm trong `cookpad_data/`, hình và dự án Gephi nằm trong `gephi_xuat/`.

---

## Chạy lại (Windows, Python 3.12)

Mở cửa sổ lệnh trong thư mục `MaNguon_va_DuLieu`:

```powershell
pip install -r requirements.txt
python build_graph.py --input cookpad_data\clean_v5\recipe_ingredients.csv --out cookpad_data\graph_v5 --min-recipes 5 --min-cooc 3 --write
python analyze_graph.py --graph cookpad_data\graph_v5 --out cookpad_data\analysis_v5
python analyze_full_network.py --input cookpad_data\clean_v5\recipe_ingredients.csv --core-stats cookpad_data\analysis_v5\network_stats.json --core-nodes cookpad_data\analysis_v5\centrality.csv --outdir cookpad_data\full_network
python make_report.py --analysis cookpad_data\analysis_v5 --out BaoCao_KetQua.html --cleaning cookpad_data\clean_v5c\cleaning_log.json --gephi-dir gephi_xuat --app-url https://sna-cookpad-app-hat.streamlit.app/
streamlit run app.py
```

Không cần thu thập lại dữ liệu.
