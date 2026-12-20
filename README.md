# Mạng đồng xuất hiện nguyên liệu trong công thức Việt Nam

Bài nộp học phần **Phân tích mạng xã hội** (giảng viên: TS. Phạm Nguyễn Huy Phương).
Học viên: Hoàng Anh Trúc, MSHV 1001260029, lớp CH10CNTTUD01.

Dữ liệu: công thức trên Cookpad Việt Nam, chỉ dùng cho học tập. Ứng dụng không phải sản phẩm chính thức của Cookpad.

**Ứng dụng demo:** https://sna-cookpad-app-hat.streamlit.app/ (mã nguồn riêng: https://github.com/TrucHoangAnh/sna-cookpad-app)

## Tóm tắt kết quả
- 4.000 công thức thô, sau làm sạch còn 3.872 công thức, 32.318 dòng nguyên liệu (record), 6.446 nguyên liệu khác nhau.
- Mạng lõi dùng để phân tích: 652 nút, 5.697 cạnh (nguyên liệu có từ 5 công thức, cạnh cần từ 3 công thức chung và NPMI > 0), 10 cộng đồng Louvain, modularity 0,38.
- Mạng đầy đủ (bổ sung, để mô tả quy mô): 6.446 nút, 78.601 cạnh. Chỉ mô tả, không phân tích cộng đồng vì 73% nút chỉ có trong 1 công thức và 85% cạnh chỉ có 1 công thức chung.

## Cấu trúc thư mục
| Thư mục | Nội dung |
|---|---|
| `BaoCao/` | Báo cáo đề tài (docx và pdf), báo cáo dạng bài báo 2 cột, tài liệu crawl và làm sạch, phần visualization Gephi |
| `BaoCao_HTML/` | Trang kết quả `BaoCao_KetQua_SNA_HOANGANHTRUC.html` (tải về rồi mở bằng trình duyệt) |
| `Slide/` | Bài trình bày `bai_trinh_bay_SNA.pptx` (21 slide) |
| `MaNguon_va_DuLieu/` | Mã nguồn Python, dữ liệu, kết quả phân tích, tệp Gephi |

Trong `MaNguon_va_DuLieu/`: `crawl_cookpad.py`, `clean_ingredients.py`, `build_graph.py`, `analyze_graph.py`, `analyze_full_network.py`, `make_report.py`, `app.py`, `sna_core.py`. Dữ liệu ở `cookpad_data/` (thô, sạch, mạng, phân tích, mạng đầy đủ), hình và dự án Gephi ở `gephi_xuat/`.
`cookpad_data/recipes.jsonl` đã bỏ trường tên tác giả công thức.

## Chạy lại (Windows, Python 3.12)
Mở cửa sổ lệnh trong thư mục `MaNguon_va_DuLieu`:
```
pip install -r requirements.txt
python build_graph.py --input cookpad_data\clean_v5\recipe_ingredients.csv --out cookpad_data\graph_v5 --min-recipes 5 --min-cooc 3 --write
python analyze_graph.py --graph cookpad_data\graph_v5 --out cookpad_data\analysis_v5
python analyze_full_network.py --input cookpad_data\clean_v5\recipe_ingredients.csv --core-stats cookpad_data\analysis_v5\network_stats.json --core-nodes cookpad_data\analysis_v5\centrality.csv --outdir cookpad_data\full_network
python make_report.py --analysis cookpad_data\analysis_v5 --out BaoCao_KetQua.html --cleaning cookpad_data\clean_v5c\cleaning_log.json --gephi-dir gephi_xuat --app-url https://sna-cookpad-app-hat.streamlit.app/
streamlit run app.py
```
Không cần thu thập lại dữ liệu.
