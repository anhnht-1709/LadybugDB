# Đồ án cuối kỳ môn Lý thuyết đồ thị – LadybugDB

Kho lưu trữ mã nguồn thực hành và hình ảnh minh họa cho đồ án cuối kỳ môn **Lý thuyết đồ thị** (GVHD: **Nguyễn An Tế** – Khoa Công nghệ Thông tin Kinh doanh, UEH), tìm hiểu và triển khai hệ quản trị cơ sở dữ liệu đồ thị nhúng **LadybugDB** bằng **Python** và ngôn ngữ truy vấn **Cypher**.

### Thành viên thực hiện

| Họ và tên | MSSV | Phụ trách chính |
| :--- | :--- | :--- |
| Nguyễn Hoàng Trâm Anh | 31251025969 | Nhóm trưởng; Mở đầu, Kết luận; Tổng hợp báo cáo; Kiểm thử; Phân tích Chương 3 |
| Lê Thiên Đức | 31251022337 | Lý thuyết đồ thị; Mô hình dữ liệu LadybugDB; Giải tay BFS, Dijkstra; Slide thuyết trình |
| Nguyễn Đăng Hoàng Ân | 31251026831 | Kiến trúc hệ thống LadybugDB; Ngôn ngữ Cypher; Đối chiếu SQL |
| Nguyễn Hoàng Dự | 31251026684 | Cài đặt Python; Khởi tạo Campus Graph (`01_setup_db.py`); Truy vấn cơ bản (`02_basic_queries.py`) |
| Đinh Vinh Danh | 31251027589 | Truy vấn đường đi ngắn nhất (`03_shortest_path.py`); Benchmark (`04_benchmark.py`); Phân tích mở rộng (`05_campus_analysis.py`) |

---

## 1. Giới thiệu bài toán minh họa: Campus Graph

Để thể hiện rõ cả khả năng truy vấn thuộc tính (tương đương `SELECT ... FROM ... WHERE` trong SQL) lẫn các thuật toán tìm đường đi ngắn nhất trong Lý thuyết đồ thị, đồ án xây dựng mô hình **Campus Graph** (bản đồ khuôn viên trường kết hợp dữ liệu học tập của sinh viên) trong cùng một cơ sở dữ liệu đồ thị thuộc tính có lược đồ chặt chẽ (*Structured Property Graph*):

| Thành phần | Tên bảng | Thuộc tính chính | Mô tả |
| :--- | :--- | :--- | :--- |
| `NODE TABLE` | `SinhVien` | `ma_sv` (PK), `ten`, `lop` | 6 sinh viên |
| `NODE TABLE` | `MonHoc` | `ma_mon` (PK), `ten_mon`, `tin_chi` | 4 môn học |
| `NODE TABLE` | `ToaNha` | `ma` (PK), `ten` | 8 tòa nhà (`KTX`, `A`, `B`, `C`, `TV`, `CT`, `TN`, `TD`) |
| `REL TABLE` | `HOC` (`SinhVien -> MonHoc`) | `diem` | Điểm thi của sinh viên theo từng môn |
| `REL TABLE` | `HOC_TAI` (`MonHoc -> ToaNha`) | `phong` | Địa điểm (tòa nhà, phòng học) của từng môn |
| `REL TABLE` | `LOI_DI` (`ToaNha -> ToaNha`) | `met` | 13 lối đi giữa các tòa nhà với trọng số là độ dài (mét) |

---

## 2. Các truy vấn minh họa trong đồ án

1. **Tìm sinh viên có điểm thi cao nhất** môn *Lý thuyết đồ thị* (`WITH MAX(h.diem)` xử lý đủ trường hợp đồng điểm cao nhất).
2. **Tính điểm trung bình và xếp hạng** sinh viên (tổng hợp `AVG`, `ORDER BY` và xếp hạng có xử lý đồng hạng).
3. **Lọc danh sách sinh viên trượt môn** (`WHERE h.diem < 5.0`).
4. **Đường đi ngắn nhất không trọng số (`SHORTEST` / `ALL SHORTEST` – BFS):** từ `KTX` đến tòa `C` qua ít tòa nhà nhất (`KTX -> A -> C`, 2 cạnh, tổng 850 m).
5. **Đường đi ngắn nhất có trọng số (`WSHORTEST` / `ALL WSHORTEST` – Dijkstra):** từ `KTX` đến tòa `C` có tổng độ dài nhỏ nhất (`KTX -> CT -> TV -> C`, 3 cạnh, tổng 450 m).
6. **Truy vấn tổng hợp đa bước:** tìm lộ trình ngắn nhất từ `KTX` đến lớp *Lý thuyết đồ thị* của sinh viên `SV01` – Nguyễn Văn An (`KTX -> CT -> B`, phòng `B201`, tổng 370 m).
7. **Benchmark hiệu năng (`04_benchmark.py`):** đo chi phí cố định (`RETURN 1`) và thời gian trung vị trên `20` cặp đỉnh ngẫu nhiên giữa **LadybugDB (`WSHORTEST`)** và **Python thuần (Dijkstra `heapq`)** trên đồ thị vô hướng liên thông ngẫu nhiên (bậc trung bình = 6, `seed = 42`) ở các quy mô `100`, `1.000`, `5.000`, `10.000` đỉnh; xuất CSV, SVG và bảng PNG.
8. **Phân tích mở rộng Campus Graph (`05_campus_analysis.py`):**
   - Tính bậc đỉnh, phân loại vai trò tòa nhà và kiểm chứng định lý bắt tay (`26 = 2 × 13`) trực tiếp bằng Cypher.
   - Kiểm tra điểm nghẽn kết nối (đỉnh khớp, cầu và tính 2-liên thông của khuôn viên bằng BFS trên Python).
   - Mô phỏng đóng lối đi `CT - TV` trực tiếp bằng bộ lọc đệ quy Cypher (`WHERE offset(id(r)) <> $offset_dong`) trên DB mở chỉ đọc, đối chiếu chéo với Dijkstra Python (`450 m -> 530 m`, tăng `80 m` / `+17.8%`).
9. **Đối chiếu Cypher và SQL (`06_sql_compare.py`):** chạy song song Câu 6 trên LadybugDB và SQLite (`WITH RECURSIVE`), xác nhận đầu ra khớp 100%.
10. **Trực quan hóa kết quả `SHORTEST` / `WSHORTEST` bằng NetworkX (`07_render_figures.py`):** đọc trực tiếp đỉnh `ToaNha` và cạnh `LOI_DI` từ `src/campus_graph.lbdb`, chạy truy vấn `SHORTEST` và `WSHORTEST` trên LadybugDB rồi tô màu đúng tuyến đường trả về trên sơ đồ NetworkX (hỗ trợ đổi cặp đỉnh qua `--from`, `--to`).

### Ví dụ truy vấn Cypher tiêu biểu (Câu 6)

```cypher
MATCH (s:SinhVien)-[:HOC]->(m:MonHoc)-[ht:HOC_TAI]->(dich:ToaNha)
WHERE s.ma_sv = $ma_sv AND m.ma_mon = $ma_mon
MATCH p = (dau:ToaNha)-[:LOI_DI* WSHORTEST(met)]-(dich)
WHERE dau.ma = $diem_dau
RETURN s.ma_sv AS ma_sv, s.ten AS ten_sinh_vien,
       m.ten_mon AS ten_mon_hoc, dich.ma AS toa_nha, ht.phong AS phong,
       properties(nodes(p), 'ma') AS lo_trinh,
       properties(rels(p), 'met') AS met_tung_canh,
       list_sum(properties(rels(p), 'met')) AS tong_met
```

Kết quả mẫu:

```text
SV01 | Nguyễn Văn An | Lý thuyết đồ thị | B | B201 | KTX -> CT -> B | 150 + 220 | 370
```

---

## 3. Cấu trúc thư mục

```text
.
├── README.md                  # Tài liệu giới thiệu và hướng dẫn chạy dự án
├── requirements.txt           # Thư viện Python cần cài đặt (ladybug, pillow, networkx, matplotlib)
├── .gitignore                 # Loại trừ môi trường ảo, DB tạm và CSV sinh tự động
├── images/                    # Sơ đồ kiến trúc, Campus Graph, lộ trình, ảnh terminal và biểu đồ benchmark
│   ├── ladybug_architecture.png # Sơ đồ kiến trúc 3 tầng của LadybugDB (Hình 1.1)
│   ├── ladybug_architecture.svg # Bản vector sơ đồ kiến trúc LadybugDB
│   ├── campus_schema.png      # Lược đồ dữ liệu Campus Graph (Hình 1.2)
│   ├── campus_schema.svg      # Bản vector lược đồ Campus Graph
│   ├── campus_graph.png       # Sơ đồ mạng lưới 8 tòa nhà, 13 lối đi (Hình 1.3)
│   ├── campus_graph.svg       # Bản vector sơ đồ Campus Graph
│   ├── mo_hinh_campus_graph.png # Mô hình Campus Graph đọc từ LadybugDB (Hình 2.1)
│   ├── basic_queries.png      # Ảnh chụp terminal chạy Câu 1–3 (Hình 2.2)
│   ├── shortest_path.png      # Ảnh chụp terminal chạy Câu 4–6 và ALL SHORTEST / ALL WSHORTEST (Hình 2.4)
│   ├── campus_analysis.png    # Ảnh chụp terminal chạy phân tích mở rộng Campus Graph (Hình 3.2)
│   ├── lo_trinh_cau4.png      # Lộ trình Câu 4 (SHORTEST)
│   ├── lo_trinh_cau5.png      # Lộ trình Câu 5 (WSHORTEST)
│   ├── lo_trinh_cau6.png      # Lộ trình Câu 6 (truy vấn tổng hợp)
│   ├── so_sanh_cau4_cau5.png  # So sánh lộ trình Câu 4 và Câu 5 (Hình 2.3)
│   ├── ket_qua_shortest_wshortest.png # Sơ đồ đáp án SHORTEST & WSHORTEST từ LadybugDB
│   ├── benchmark_comparison.png # Biểu đồ so sánh thời gian benchmark (Hình 3.1)
│   ├── benchmark_comparison.svg # Bản vector biểu đồ benchmark
│   └── benchmark_table.png    # Bảng số liệu benchmark (đồng bộ với biểu đồ)
├── src/                       # Mã nguồn Python thực hành
│   ├── graph_utils.py         # Hàm BFS, Dijkstra (heapq) và vẽ sơ đồ NetworkX/Matplotlib dùng chung
│   ├── 01_setup_db.py         # Khởi tạo lược đồ (NODE/REL TABLE), nạp dữ liệu và hiển thị Campus Graph
│   ├── 02_basic_queries.py    # Thực thi và hiển thị trực quan Câu 1–3 (lọc, tổng hợp, xếp hạng)
│   ├── 03_shortest_path.py    # Thực thi và vẽ sơ đồ đường đi ngắn nhất (Câu 4–6, ALL SHORTEST/WSHORTEST)
│   ├── 04_benchmark.py        # Benchmark hiệu năng Python thuần vs LadybugDB và hiển thị biểu đồ/bảng
│   ├── 05_campus_analysis.py  # Bậc đỉnh, định lý bắt tay, 2-liên thông, lọc đệ quy đóng lối đi và vẽ sơ đồ
│   ├── 06_sql_compare.py      # Đối chiếu Câu 6 giữa LadybugDB (Cypher) và SQLite (SQL) kèm sơ đồ & bảng
│   └── 07_render_figures.py   # Tổng hợp chạy truy vấn đồ thị từ LadybugDB và hiển thị 4 sơ đồ NetworkX
└── tests/                     # Bộ kiểm thử tự động (unittest)
    └── test_campus_graph.py   # Xác minh toàn bộ kết quả chuẩn Câu 1–6 và bài toán mở rộng
```

---

## 4. Hướng dẫn cài đặt và chạy chương trình

**Yêu cầu:** Python 3.9 trở lên (nhóm đã kiểm thử trên Python 3.14 với `ladybug` 0.22.3).

```bash
# Bước 1: Tạo và kích hoạt môi trường ảo
python3 -m venv .venv
source .venv/bin/activate      # macOS / Linux
# .venv\Scripts\activate       # Windows (Command Prompt / PowerShell)

# Bước 2: Cài đặt thư viện LadybugDB
pip install -r requirements.txt

# Bước 3: Chạy lần lượt các kịch bản thực hành
python src/01_setup_db.py          # tạo src/campus_graph.lbdb
python src/02_basic_queries.py
python src/03_shortest_path.py
python src/04_benchmark.py         # đo hiệu năng và hiển thị biểu đồ/bảng trực tiếp
python src/05_campus_analysis.py   # phân tích mở rộng Campus Graph và hiển thị sơ đồ
python src/06_sql_compare.py       # đối chiếu Câu 6: LadybugDB vs SQLite
python src/07_render_figures.py    # tổng hợp chạy truy vấn đồ thị và hiển thị 4 sơ đồ NetworkX

# Bước 4: Chạy bộ kiểm thử tự động
python -m unittest discover -s tests -v
```

> **Lưu ý:**
> - Nếu đã có `src/campus_graph.lbdb` từ lần chạy trước, `01_setup_db.py` sẽ dừng để tránh ghi đè. Dùng `python src/01_setup_db.py --reset` để xóa và tạo lại database.
> - Toàn bộ các script `01`–`07` dựng và hiển thị trực tiếp đáp án bằng **NetworkX + Matplotlib** từ dữ liệu và kết quả truy vấn trên LadybugDB (không tạo/lưu ảnh tĩnh; thêm `--no-show` nếu chỉ muốn xem kết quả trên terminal).
> - Script `07_render_figures.py` hỗ trợ đổi cặp đỉnh đầu–cuối tùy ý (ví dụ `python src/07_render_figures.py --from TD --to C`); riêng `04_benchmark.py` hỗ trợ thêm `--save` nếu muốn xuất lại CSV/SVG/PNG.

---

## 5. Lưu ý quản lý mã nguồn

- Mọi tệp cơ sở dữ liệu sinh ra trong quá trình chạy thử (`db/`, `*.lbug`, `*.lbdb`, `*.lbdb.wal`) và môi trường ảo (`.venv/`) đều được loại trừ trong `.gitignore` để giữ kho lưu trữ sạch sẽ.
- Phân công cụ thể các thành viên và lịch sử đóng góp được quản lý qua nhánh và Pull Request trên kho lưu trữ này (nhánh `main` lưu trữ phiên bản chính thức).
