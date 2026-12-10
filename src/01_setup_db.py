"""Khởi tạo cơ sở dữ liệu Campus Graph cho đồ án Lý thuyết đồ thị."""
import argparse
import shutil
from pathlib import Path

import ladybug as lb

try:
    from graph_utils import (
        doc_do_thi_campus_nx,
        hien_thi_figure,
        khoi_tao_matplotlib,
        ve_panel_campus,
    )
except ImportError:
    from src.graph_utils import (
        doc_do_thi_campus_nx,
        hien_thi_figure,
        khoi_tao_matplotlib,
        ve_panel_campus,
    )


THU_MUC = Path(__file__).resolve().parent
DUONG_DAN_DB = THU_MUC / "campus_graph.lbdb"
DUONG_DAN_WAL = Path(str(DUONG_DAN_DB) + ".wal")

TOA_NHA = [
    ("KTX", "Ký túc xá"),
    ("A", "Hành chính"),
    ("B", "CNTT"),
    ("C", "Giảng đường trung tâm"),
    ("TV", "Thư viện"),
    ("CT", "Căng tin"),
    ("TN", "Khu thí nghiệm"),
    ("TD", "Nhà thi đấu"),
]

MON_HOC = [
    ("LTDT", "Lý thuyết đồ thị", 3, "B", "B201"),
    ("CSDL", "Cơ sở dữ liệu", 3, "C", "C302"),
    ("CTDL", "Cấu trúc dữ liệu & Giải thuật", 4, "TN", "TN105"),
    ("MMT", "Mạng máy tính", 3, "A", "A102"),
]

SINH_VIEN = [
    ("SV01", "Nguyễn Văn An", "CNTT01"),
    ("SV02", "Trần Thị Bình", "CNTT01"),
    ("SV03", "Lê Hoàng Cường", "CNTT02"),
    ("SV04", "Phạm Minh Dung", "CNTT02"),
    ("SV05", "Hoàng Quốc Em", "CNTT01"),
    ("SV06", "Vũ Thảo Phương", "CNTT02"),
]

DIEM_THI = {
    "SV01": {"LTDT": 8.5, "CSDL": 7.5, "CTDL": 8.0},
    "SV02": {"LTDT": 9.5, "CSDL": 9.0, "MMT": 8.5},
    "SV03": {"LTDT": 4.0, "CSDL": 6.5, "CTDL": 5.5},
    "SV04": {"LTDT": 7.0, "CTDL": 9.0, "MMT": 8.0},
    "SV05": {"CSDL": 4.5, "CTDL": 4.0, "MMT": 6.0},
    "SV06": {"LTDT": 8.0, "CSDL": 8.5, "MMT": 9.0},
}

# Mỗi lối đi chỉ lưu một quan hệ; truy vấn sẽ xét quan hệ theo cả hai chiều.
LOI_DI = [
    ("KTX", "A", 450),
    ("KTX", "CT", 150),
    ("KTX", "TD", 200),
    ("A", "C", 400),
    ("A", "TV", 180),
    ("CT", "TV", 120),
    ("CT", "B", 220),
    ("TD", "B", 250),
    ("TV", "C", 180),
    ("TV", "TN", 260),
    ("B", "C", 160),
    ("B", "TN", 140),
    ("TN", "C", 150),
]


def xoa_du_lieu_cu(duong_dan: Path) -> None:
    """Xóa đúng database Campus Graph cũ và tệp WAL của nó."""
    if duong_dan.is_dir():
        shutil.rmtree(duong_dan)
    elif duong_dan.exists():
        duong_dan.unlink()


def tao_luoc_do(conn: lb.Connection) -> None:
    """Tạo các bảng nút và bảng quan hệ."""
    conn.execute(
        "CREATE NODE TABLE SinhVien(" 
        "ma_sv STRING PRIMARY KEY, ten STRING, lop STRING)"
    )
    conn.execute(
        "CREATE NODE TABLE MonHoc(" 
        "ma_mon STRING PRIMARY KEY, ten_mon STRING, tin_chi INT64)"
    )
    conn.execute(
        "CREATE NODE TABLE ToaNha(ma STRING PRIMARY KEY, ten STRING)"
    )
    conn.execute(
        "CREATE REL TABLE HOC(FROM SinhVien TO MonHoc, diem DOUBLE)"
    )
    conn.execute(
        "CREATE REL TABLE HOC_TAI(FROM MonHoc TO ToaNha, phong STRING)"
    )
    conn.execute(
        "CREATE REL TABLE LOI_DI(FROM ToaNha TO ToaNha, met INT64)"
    )


def nap_du_lieu(conn: lb.Connection) -> None:
    """Nạp nút và quan hệ Campus Graph từ các danh sách dữ liệu."""
    for ma, ten in TOA_NHA:
        conn.execute(
            "CREATE (:ToaNha {ma: $ma, ten: $ten})",
            parameters={"ma": ma, "ten": ten},
        )

    for ma_mon, ten_mon, tin_chi, ma_toa, phong in MON_HOC:
        conn.execute(
            "CREATE (:MonHoc {ma_mon: $ma_mon, ten_mon: $ten_mon, "
            "tin_chi: $tin_chi})",
            parameters={
                "ma_mon": ma_mon,
                "ten_mon": ten_mon,
                "tin_chi": tin_chi,
            },
        )
        conn.execute(
            "MATCH (m:MonHoc {ma_mon: $ma_mon}), "
            "(t:ToaNha {ma: $ma_toa}) "
            "CREATE (m)-[:HOC_TAI {phong: $phong}]->(t)",
            parameters={"ma_mon": ma_mon, "ma_toa": ma_toa, "phong": phong},
        )

    for ma_sv, ten, lop in SINH_VIEN:
        conn.execute(
            "CREATE (:SinhVien {ma_sv: $ma_sv, ten: $ten, lop: $lop})",
            parameters={"ma_sv": ma_sv, "ten": ten, "lop": lop},
        )

    for ma_sv, cac_mon in DIEM_THI.items():
        for ma_mon, diem in cac_mon.items():
            conn.execute(
                "MATCH (s:SinhVien {ma_sv: $ma_sv}), "
                "(m:MonHoc {ma_mon: $ma_mon}) "
                "CREATE (s)-[:HOC {diem: $diem}]->(m)",
                parameters={"ma_sv": ma_sv, "ma_mon": ma_mon, "diem": diem},
            )

    for ma_dau, ma_cuoi, so_met in LOI_DI:
        conn.execute(
            "MATCH (a:ToaNha {ma: $ma_dau}), (b:ToaNha {ma: $ma_cuoi}) "
            "CREATE (a)-[:LOI_DI {met: $so_met}]->(b)",
            parameters={"ma_dau": ma_dau, "ma_cuoi": ma_cuoi, "so_met": so_met},
        )


def hien_thi_so_do_setup(conn: lb.Connection) -> None:
    """Đọc lại số lượng bảng và mạng lưới Campus Graph từ DB rồi vẽ trực tiếp bằng NetworkX."""
    import networkx as nx

    plt = khoi_tao_matplotlib()
    do_thi = doc_do_thi_campus_nx(conn)

    so_sv = int(next(iter(conn.execute("MATCH (s:SinhVien) RETURN COUNT(s)")))[0])
    so_mh = int(next(iter(conn.execute("MATCH (m:MonHoc) RETURN COUNT(m)")))[0])
    so_tn = int(next(iter(conn.execute("MATCH (t:ToaNha) RETURN COUNT(t)")))[0])
    so_hoc = int(next(iter(conn.execute("MATCH ()-[r:HOC]->() RETURN COUNT(r)")))[0])
    so_ht = int(next(iter(conn.execute("MATCH ()-[r:HOC_TAI]->() RETURN COUNT(r)")))[0])
    so_ld = int(next(iter(conn.execute("MATCH ()-[r:LOI_DI]->() RETURN COUNT(r)")))[0])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.8), facecolor="#f8fafc")
    ax1.set_facecolor("#f8fafc")

    # Panel trái: Lược đồ Structured Property Graph dựng từ thống kê thực tế trong DB
    luoc_do = nx.DiGraph()
    luoc_do.add_nodes_from(["SinhVien", "MonHoc", "ToaNha"])
    luoc_do.add_edges_from([("SinhVien", "MonHoc"), ("MonHoc", "ToaNha")])
    pos_ld = {"SinhVien": (1.0, 3.0), "MonHoc": (4.5, 3.0), "ToaNha": (8.0, 3.0)}

    nx.draw_networkx_nodes(
        luoc_do,
        pos_ld,
        ax=ax1,
        node_size=5200,
        node_color=["#dbeafe", "#d1fae5", "#ffedd5"],
        edgecolors=["#2563eb", "#059669", "#ea580c"],
        linewidths=2.6,
    )
    nx.draw_networkx_edges(
        luoc_do,
        pos_ld,
        ax=ax1,
        edge_color="#334155",
        width=2.6,
        arrows=True,
        arrowstyle="-|>",
        arrowsize=22,
        min_source_margin=44,
        min_target_margin=44,
    )
    nhan_nut = {
        "SinhVien": f"SinhVien\n({so_sv} nút)",
        "MonHoc": f"MonHoc\n({so_mh} nút)",
        "ToaNha": f"ToaNha\n({so_tn} nút)",
    }
    nx.draw_networkx_labels(
        luoc_do, pos_ld, labels=nhan_nut, ax=ax1, font_size=9.5, font_weight="bold", font_color="#0f172a"
    )
    ax1.text(2.75, 3.38, f"HOC (diem)\n{so_hoc} cạnh", ha="center", va="bottom", fontsize=9, fontweight="bold", color="#1e293b")
    ax1.text(6.25, 3.38, f"HOC_TAI (phong)\n{so_ht} cạnh", ha="center", va="bottom", fontsize=9, fontweight="bold", color="#1e293b")

    # Vòng tự nối LOI_DI trên ToaNha
    ax1.annotate(
        "",
        xy=(8.45, 3.55),
        xytext=(7.55, 3.55),
        arrowprops={"arrowstyle": "-|>", "color": "#ea580c", "lw": 2.6, "connectionstyle": "arc3,rad=-1.35"},
    )
    ax1.text(8.0, 4.75, f"LOI_DI (met)\n{so_ld} lối đi 2 chiều", ha="center", va="bottom", fontsize=9, fontweight="bold", color="#c2410c")
    ax1.text(
        4.5,
        1.45,
        f"Dữ liệu đã đọc lại từ LadybugDB: {so_sv + so_mh + so_tn} đỉnh · {so_hoc + so_ht + so_ld} quan hệ",
        ha="center",
        va="center",
        fontsize=9.3,
        color="#334155",
        bbox={"boxstyle": "round,pad=0.45", "fc": "#ffffff", "ec": "#cbd5e1"},
    )
    ax1.set_title("Lược đồ Campus Graph (đọc từ LadybugDB)", fontsize=12.5, fontweight="bold", color="#0f172a", pad=12)
    ax1.set_xlim(-0.4, 9.6)
    ax1.set_ylim(0.6, 5.5)
    ax1.axis("off")

    # Panel phải: Mạng lưới 8 tòa nhà và 13 lối đi đọc từ DB
    ve_panel_campus(
        ax2,
        do_thi,
        tieu_de=f"Mạng lưới lối đi bộ ({so_tn} tòa nhà · {so_ld} lối đi)",
        chu_thich_duoi="Đọc trực tiếp bảng ToaNha và LOI_DI từ src/campus_graph.lbdb",
    )

    fig.suptitle(
        "Kết quả khởi tạo cơ sở dữ liệu Campus Graph trên LadybugDB",
        fontsize=14.5,
        fontweight="bold",
        color="#0f172a",
        y=0.98,
    )
    fig.tight_layout(rect=(0.01, 0.03, 0.99, 0.93))
    hien_thi_figure(fig)


def main() -> None:
    """Tạo mới database; chỉ xóa database cũ khi người dùng truyền --reset."""
    bo_doc = argparse.ArgumentParser(
        description="Khởi tạo database Campus Graph dùng cho các truy vấn đồ thị."
    )
    bo_doc.add_argument(
        "--reset",
        action="store_true",
        help="xóa database Campus Graph cũ trước khi tạo lại",
    )
    bo_doc.add_argument(
        "--no-show",
        action="store_true",
        help="không tự động mở sơ đồ sau khi tạo database",
    )
    tuy_chon = bo_doc.parse_args()

    if DUONG_DAN_DB.exists() or DUONG_DAN_WAL.exists():
        if not tuy_chon.reset:
            raise SystemExit(
                f"Database đã tồn tại ở {DUONG_DAN_DB}. "
                "Chạy lại với --reset nếu muốn xóa và tạo mới."
            )
        xoa_du_lieu_cu(DUONG_DAN_DB)
        xoa_du_lieu_cu(DUONG_DAN_WAL)
        print("Đã xóa database Campus Graph cũ.")

    db = lb.Database(str(DUONG_DAN_DB))
    conn = lb.Connection(db)
    try:
        tao_luoc_do(conn)
        nap_du_lieu(conn)
        print(f"Đã tạo database Campus Graph tại: {DUONG_DAN_DB}")
        print("Đã nạp 8 tòa nhà, 4 môn học, 6 sinh viên và 13 lối đi.")
        hien_thi_so_do_setup(conn)
    finally:
        conn.close()
        db.close()


if __name__ == "__main__":
    main()
