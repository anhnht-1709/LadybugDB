"""Chạy ba truy vấn đường đi ngắn nhất (Câu 4–6) trên Campus Graph."""
from pathlib import Path

import ladybug as lb

try:
    from graph_utils import (
        doc_do_thi_campus_nx,
        hien_thi_figure,
        khoi_tao_matplotlib,
        ve_panel_so_sanh_hai_tuyen,
        ve_panel_tuyen_duong,
    )
except ImportError:
    from src.graph_utils import (
        doc_do_thi_campus_nx,
        hien_thi_figure,
        khoi_tao_matplotlib,
        ve_panel_so_sanh_hai_tuyen,
        ve_panel_tuyen_duong,
    )


THU_MUC = Path(__file__).resolve().parent
DUONG_DAN_DB = THU_MUC / "campus_graph.lbdb"

# Ghi chú chung cho cả ba câu:
# - LOI_DI chỉ lưu một chiều (xem 01_setup_db.py), nên mẫu cạnh được viết
#   KHÔNG có mũi tên: -[:LOI_DI* ...]-  để đi được cả hai chiều.
# - Tổng số mét lấy từ danh sách properties(rels(p), 'met') rồi cộng bằng
#   list_sum, không dùng cost(p) vì hàm này làm ladybug 0.22.3 bị crash.
# - Campus có 8 tòa nhà nên một đường đi đơn dài tối đa 7 cạnh -> cận 1..7.

TRUY_VAN = [
    (
        "Câu 4 - Đường từ KTX đến C qua ít tòa nhà nhất (SHORTEST / BFS)",
        """MATCH p = (dau:ToaNha)-[:LOI_DI* SHORTEST 1..7]-(cuoi:ToaNha)
        WHERE dau.ma = $diem_dau AND cuoi.ma = $diem_cuoi
        RETURN properties(nodes(p), 'ma') AS lo_trinh,
               length(p) AS so_canh,
               properties(rels(p), 'met') AS met_tung_canh,
               list_sum(properties(rels(p), 'met')) AS tong_met""",
        {"diem_dau": "KTX", "diem_cuoi": "C"},
    ),
    (
        "Câu 5 - Đường từ KTX đến C có tổng số mét nhỏ nhất (WSHORTEST / Dijkstra)",
        """MATCH p = (dau:ToaNha)-[:LOI_DI* WSHORTEST(met)]-(cuoi:ToaNha)
        WHERE dau.ma = $diem_dau AND cuoi.ma = $diem_cuoi
        RETURN properties(nodes(p), 'ma') AS lo_trinh,
               length(p) AS so_canh,
               properties(rels(p), 'met') AS met_tung_canh,
               list_sum(properties(rels(p), 'met')) AS tong_met""",
        {"diem_dau": "KTX", "diem_cuoi": "C"},
    ),
    (
        "Câu 6 - Nguyễn Văn An (SV01) đi từ KTX đến lớp Lý thuyết đồ thị",
        # MATCH thứ nhất: lọc theo khóa chính ma_sv (tránh trùng họ tên), lần theo
        # SinhVien -HOC-> MonHoc -HOC_TAI-> ToaNha để tìm tòa nhà và phòng học.
        # MATCH thứ hai: dùng chính tòa nhà đó làm đích cho WSHORTEST.
        """MATCH (s:SinhVien)-[:HOC]->(m:MonHoc)-[ht:HOC_TAI]->(dich:ToaNha)
        WHERE s.ma_sv = $ma_sv AND m.ma_mon = $ma_mon
        MATCH p = (dau:ToaNha)-[:LOI_DI* WSHORTEST(met)]-(dich)
        WHERE dau.ma = $diem_dau
        RETURN s.ma_sv AS ma_sv, s.ten AS ten_sinh_vien,
               m.ten_mon AS ten_mon_hoc,
               dich.ma AS toa_nha, ht.phong AS phong,
               properties(nodes(p), 'ma') AS lo_trinh,
               properties(rels(p), 'met') AS met_tung_canh,
               list_sum(properties(rels(p), 'met')) AS tong_met""",
        {"ma_sv": "SV01", "ma_mon": "LTDT", "diem_dau": "KTX"},
    ),
    (
        "Mở rộng - Tất cả đường ít cạnh nhất từ KTX đến C (ALL SHORTEST)",
        """MATCH p = (dau:ToaNha)-[:LOI_DI* ALL SHORTEST 1..7]-(cuoi:ToaNha)
        WHERE dau.ma = $diem_dau AND cuoi.ma = $diem_cuoi
        RETURN properties(nodes(p), 'ma') AS lo_trinh,
               length(p) AS so_canh,
               list_sum(properties(rels(p), 'met')) AS tong_met""",
        {"diem_dau": "KTX", "diem_cuoi": "C"},
    ),
    (
        "Mở rộng - Tất cả đường tổng mét nhỏ nhất từ KTX đến C (ALL WSHORTEST)",
        """MATCH p = (dau:ToaNha)-[:LOI_DI* ALL WSHORTEST(met)]-(cuoi:ToaNha)
        WHERE dau.ma = $diem_dau AND cuoi.ma = $diem_cuoi
        RETURN properties(nodes(p), 'ma') AS lo_trinh,
               length(p) AS so_canh,
               list_sum(properties(rels(p), 'met')) AS tong_met""",
        {"diem_dau": "KTX", "diem_cuoi": "C"},
    ),
]


def dinh_dang(ten_cot: str, gia_tri) -> str:
    """Đổi danh sách tòa nhà và danh sách số mét thành chuỗi dễ đọc."""
    if ten_cot == "lo_trinh":
        return " -> ".join(gia_tri)
    if ten_cot == "met_tung_canh":
        return " + ".join(str(so_met) for so_met in gia_tri)
    return str(gia_tri)


def in_ket_qua(conn: lb.Connection, tieu_de: str, cau_lenh: str, tham_so: dict) -> list[list]:
    """Chạy một truy vấn, in tên cột cùng các dòng kết quả và trả về các dòng dữ liệu."""
    ket_qua = conn.execute(cau_lenh, parameters=tham_so)
    ten_cot = ket_qua.get_column_names()
    cac_dong = [list(dong) for dong in ket_qua]
    print(tieu_de)
    print(" | ".join(ten_cot))
    print("-" * (len(" | ".join(ten_cot))))
    for dong in cac_dong:
        print(" | ".join(dinh_dang(cot, gia_tri) for cot, gia_tri in zip(ten_cot, dong)))
    print()
    return cac_dong


def hien_thi_so_do_duong_di(conn: lb.Connection, ket_qua_cac_cau: list[list[list]]) -> None:
    """Vẽ 4 sơ đồ NetworkX (Câu 4, Câu 5, So sánh 4–5, Câu 6) từ kết quả truy vấn LadybugDB."""
    plt = khoi_tao_matplotlib()
    do_thi = doc_do_thi_campus_nx(conn)

    # Câu 4: SHORTEST (lo_trinh, so_canh, met_tung_canh, tong_met)
    lo_trinh_c4, so_canh_c4, met_c4, tong_c4 = ket_qua_cac_cau[0][0]
    kq_c4 = {
        "lo_trinh": list(lo_trinh_c4),
        "so_canh": int(so_canh_c4),
        "met_tung_canh": [int(m) for m in met_c4],
        "tong_met": int(tong_c4),
    }

    # Câu 5: WSHORTEST
    lo_trinh_c5, so_canh_c5, met_c5, tong_c5 = ket_qua_cac_cau[1][0]
    kq_c5 = {
        "lo_trinh": list(lo_trinh_c5),
        "so_canh": int(so_canh_c5),
        "met_tung_canh": [int(m) for m in met_c5],
        "tong_met": int(tong_c5),
    }

    # Câu 6: (ma_sv, ten_sv, ten_mon, toa_nha, phong, lo_trinh, met_tung_canh, tong_met)
    _, ten_sv, ten_mon, _, phong, lo_trinh_c6, met_c6, tong_c6 = ket_qua_cac_cau[2][0]
    tuyen_c6 = list(lo_trinh_c6)
    phep_c6 = " + ".join(str(int(m)) for m in met_c6)

    fig, axes = plt.subplots(2, 2, figsize=(13.6, 8.4), facecolor="#f8fafc")

    phep_c4 = " + ".join(str(m) for m in kq_c4["met_tung_canh"])
    ve_panel_tuyen_duong(
        axes[0, 0],
        do_thi,
        kq_c4["lo_trinh"],
        mau_chinh="#ea580c",
        mau_nen_giua="#ffedd5",
        tieu_de="Câu 4 · Đường ít tòa nhà nhất (SHORTEST / BFS)",
        nhan_chu_thich=f"SHORTEST: {' → '.join(kq_c4['lo_trinh'])} ({kq_c4['so_canh']} cạnh · {phep_c4} = {kq_c4['tong_met']} m)",
    )

    phep_c5 = " + ".join(str(m) for m in kq_c5["met_tung_canh"])
    ve_panel_tuyen_duong(
        axes[0, 1],
        do_thi,
        kq_c5["lo_trinh"],
        mau_chinh="#1d4ed8",
        mau_nen_giua="#dbeafe",
        tieu_de="Câu 5 · Đường ít mét nhất (WSHORTEST / Dijkstra)",
        nhan_chu_thich=f"WSHORTEST: {' → '.join(kq_c5['lo_trinh'])} ({kq_c5['so_canh']} cạnh · {phep_c5} = {kq_c5['tong_met']} m)",
    )

    ve_panel_so_sanh_hai_tuyen(
        axes[1, 0],
        do_thi,
        kq_c4,
        kq_c5,
        diem_dau=kq_c4["lo_trinh"][0],
        diem_cuoi=kq_c4["lo_trinh"][-1],
    )

    ve_panel_tuyen_duong(
        axes[1, 1],
        do_thi,
        tuyen_c6,
        mau_chinh="#7c3aed",
        mau_nen_giua="#ede9fe",
        tieu_de=f"Câu 6 · {ten_sv} đến lớp {ten_mon} (phòng {phong})",
        nhan_chu_thich=f"WSHORTEST: {' → '.join(tuyen_c6)} ({len(tuyen_c6) - 1} cạnh · {phep_c6} = {int(tong_c6)} m)",
    )

    fig.suptitle(
        "Kết quả truy vấn đường đi ngắn nhất (Câu 4–6) trên LadybugDB",
        fontsize=13.5,
        fontweight="bold",
        color="#0f172a",
        y=0.985,
    )
    fig.tight_layout(rect=(0.01, 0.04, 0.99, 0.945), h_pad=2.6, w_pad=1.6)
    hien_thi_figure(fig)


def main() -> None:
    """Mở database đã tạo và chạy lần lượt các truy vấn đường đi ngắn nhất."""
    if not DUONG_DAN_DB.exists():
        raise SystemExit(
            "Chưa có campus_graph.lbdb. Hãy chạy 01_setup_db.py trước."
        )

    db = lb.Database(str(DUONG_DAN_DB), read_only=True)
    conn = lb.Connection(db)
    try:
        ket_qua_cac_cau = [
            in_ket_qua(conn, tieu_de, cau_lenh, tham_so)
            for tieu_de, cau_lenh, tham_so in TRUY_VAN
        ]
        hien_thi_so_do_duong_di(conn, ket_qua_cac_cau)
    finally:
        conn.close()
        db.close()


if __name__ == "__main__":
    main()
