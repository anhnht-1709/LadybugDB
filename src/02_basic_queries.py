"""Chạy ba truy vấn cơ bản (Câu 1–3) trên cơ sở dữ liệu Campus Graph."""
from pathlib import Path

import ladybug as lb

try:
    from graph_utils import hien_thi_figure, khoi_tao_matplotlib
except ImportError:
    from src.graph_utils import hien_thi_figure, khoi_tao_matplotlib


THU_MUC = Path(__file__).resolve().parent
DUONG_DAN_DB = THU_MUC / "campus_graph.lbdb"

TRUY_VAN = [
    (
        "Câu 1 - Sinh viên có điểm LTĐT cao nhất",
        """MATCH (s:SinhVien)-[h:HOC]->(m:MonHoc)
        WHERE m.ma_mon = $ma_mon
        WITH MAX(h.diem) AS diem_cao_nhat
        MATCH (s:SinhVien)-[h:HOC]->(m:MonHoc)
        WHERE m.ma_mon = $ma_mon AND h.diem = diem_cao_nhat
        RETURN s.ma_sv AS ma_sv, s.ten AS ten_sinh_vien,
               h.diem AS diem
        ORDER BY s.ma_sv""",
        {"ma_mon": "LTDT"},
    ),
    (
        "Câu 2 - Điểm trung bình và xếp hạng",
        """MATCH (s:SinhVien)-[h:HOC]->(m:MonHoc)
        RETURN s.ma_sv AS ma_sv, s.ten AS ten_sinh_vien,
               ROUND(AVG(h.diem), 2) AS diem_trung_binh
        ORDER BY diem_trung_binh DESC, s.ma_sv""",
        {},
    ),
    (
        "Câu 3 - Sinh viên trượt môn (điểm dưới 5)",
        """MATCH (s:SinhVien)-[h:HOC]->(m:MonHoc)
        WHERE h.diem < 5.0
        RETURN s.ma_sv AS ma_sv, s.ten AS ten_sinh_vien,
               m.ten_mon AS ten_mon_hoc, h.diem AS diem
        ORDER BY s.ten, m.ten_mon""",
        {},
    ),
]


def gan_thu_hang(cac_dong: list[list], chi_so_diem: int) -> list[list]:
    """Tính thứ hạng chuẩn (competition ranking: 1, 2, 3, 3, 5...) theo cột điểm."""
    ket_qua = []
    diem_truoc = None
    hang_hien_tai = 0
    for vi_tri, dong in enumerate(cac_dong, start=1):
        diem = dong[chi_so_diem]
        if diem != diem_truoc:
            hang_hien_tai = vi_tri
            diem_truoc = diem
        ket_qua.append([hang_hien_tai, *dong])
    return ket_qua


def in_ket_qua(conn: lb.Connection, tieu_de: str, cau_lenh: str, tham_so: dict) -> tuple[list[str], list[list]]:
    """Chạy một truy vấn, in bảng ra terminal và trả về (tên cột, các dòng kết quả)."""
    ket_qua = conn.execute(cau_lenh, parameters=tham_so)
    ten_cot = list(ket_qua.get_column_names())
    cac_dong = [list(dong) for dong in ket_qua]
    if "diem_trung_binh" in ten_cot:
        chi_so_diem = ten_cot.index("diem_trung_binh")
        ten_cot = ["thu_hang", *ten_cot]
        cac_dong = gan_thu_hang(cac_dong, chi_so_diem)

    print(tieu_de)
    print(" | ".join(ten_cot))
    print("-" * (len(" | ".join(ten_cot))))
    for dong in cac_dong:
        print(" | ".join(str(gia_tri) for gia_tri in dong))
    print()
    return ten_cot, cac_dong


def hien_thi_ket_qua_co_ban(ket_qua_3_cau: list[tuple[list[str], list[list]]]) -> None:
    """Vẽ trực tiếp biểu đồ xếp hạng và bảng đáp án Câu 1–3 từ kết quả truy vấn LadybugDB."""
    plt = khoi_tao_matplotlib()

    _, dong_c1 = ket_qua_3_cau[0]
    _, dong_c2 = ket_qua_3_cau[1]
    _, dong_c3 = ket_qua_3_cau[2]

    sv_truot = {d[0] for d in dong_c3}

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.5, 6.6), facecolor="#f8fafc")
    ax1.set_facecolor("#ffffff")
    ax2.set_facecolor("#f8fafc")

    # Panel trái: Biểu đồ cột ngang xếp hạng điểm trung bình (Câu 2)
    nhan = [f"#{d[0]}  {d[1]} - {d[2]}" for d in reversed(dong_c2)]
    diem_tb = [float(d[3]) for d in reversed(dong_c2)]
    mau_cot = []
    for d in reversed(dong_c2):
        if d[0] == 1:
            mau_cot.append("#1d4ed8")
        elif d[1] in sv_truot:
            mau_cot.append("#dc2626")
        else:
            mau_cot.append("#3b82f6")

    bars = ax1.barh(nhan, diem_tb, color=mau_cot, height=0.56, edgecolor="none")
    ax1.axvline(5.0, color="#dc2626", linestyle="--", linewidth=1.3, alpha=0.75, label="Ngưỡng đạt (5.0)")
    for bar, val in zip(bars, diem_tb):
        ax1.text(val + 0.14, bar.get_y() + bar.get_height() / 2, f"{val:.2f}", va="center", fontsize=9.5, fontweight="bold", color="#0f172a")
    ax1.set_xlim(0, 10.6)
    ax1.set_xlabel("Điểm trung bình", fontsize=10, color="#334155")
    ax1.set_title("Câu 2 · Điểm trung bình và xếp hạng (AVG / ORDER BY)", fontsize=11.8, fontweight="bold", color="#0f172a", pad=10)
    ax1.grid(axis="x", linestyle=":", alpha=0.5)
    ax1.legend(loc="lower right", fontsize=8.8)
    for spine in ("top", "right"):
        ax1.spines[spine].set_visible(False)

    # Panel phải: Bảng đáp án Câu 1 (điểm LTĐT cao nhất) và Câu 3 (trượt môn < 5.0)
    ax2.axis("off")
    ax2.set_title("Câu 1 & Câu 3 · Kết quả lọc trực tiếp từ LadybugDB", fontsize=11.8, fontweight="bold", color="#0f172a", pad=10)

    ax2.text(0.02, 0.92, "Câu 1 · Sinh viên có điểm Lý thuyết đồ thị cao nhất (WITH MAX)", fontsize=10.5, fontweight="bold", color="#1e3a8a", transform=ax2.transAxes)
    tbl1 = ax2.table(
        cellText=[[str(x) for x in r] for r in dong_c1],
        colLabels=["Mã SV", "Họ và tên", "Điểm LTĐT"],
        loc="upper center",
        bbox=[0.02, 0.70, 0.96, 0.18],
        cellLoc="center",
    )
    tbl1.auto_set_font_size(False)
    tbl1.set_fontsize(9.5)
    for (r, _), cell in tbl1.get_celld().items():
        cell.set_edgecolor("#cbd5e1")
        if r == 0:
            cell.set_facecolor("#dbeafe")
            cell.set_text_props(weight="bold", color="#1e3a8a")
        else:
            cell.set_facecolor("#ffffff")

    ax2.text(0.02, 0.57, "Câu 3 · Danh sách sinh viên trượt môn (WHERE h.diem < 5.0)", fontsize=10.5, fontweight="bold", color="#991b1b", transform=ax2.transAxes)
    tbl3 = ax2.table(
        cellText=[[str(x) for x in r] for r in dong_c3],
        colLabels=["Mã SV", "Họ và tên", "Môn học", "Điểm"],
        loc="center",
        bbox=[0.02, 0.14, 0.96, 0.39],
        cellLoc="center",
    )
    tbl3.auto_set_font_size(False)
    tbl3.set_fontsize(9.2)
    for (r, _), cell in tbl3.get_celld().items():
        cell.set_edgecolor("#cbd5e1")
        if r == 0:
            cell.set_facecolor("#fee2e2")
            cell.set_text_props(weight="bold", color="#991b1b")
        else:
            cell.set_facecolor("#ffffff")

    fig.suptitle(
        "Kết quả ba truy vấn cơ bản (Câu 1–3) trên LadybugDB",
        fontsize=14.5,
        fontweight="bold",
        color="#0f172a",
        y=0.98,
    )
    fig.tight_layout(rect=(0.01, 0.03, 0.99, 0.93))
    hien_thi_figure(fig)


def main() -> None:
    """Mở database đã tạo và chạy lần lượt các truy vấn cơ bản (Câu 1–3)."""
    if not DUONG_DAN_DB.exists():
        raise SystemExit(
            "Chưa có campus_graph.lbdb. Hãy chạy 01_setup_db.py trước."
        )

    db = lb.Database(str(DUONG_DAN_DB), read_only=True)
    conn = lb.Connection(db)
    try:
        ket_qua_3_cau = [
            in_ket_qua(conn, tieu_de, cau_lenh, tham_so)
            for tieu_de, cau_lenh, tham_so in TRUY_VAN
        ]
        hien_thi_ket_qua_co_ban(ket_qua_3_cau)
    finally:
        conn.close()
        db.close()


if __name__ == "__main__":
    main()
