"""Đối chiếu trực tiếp truy vấn Câu 6 giữa LadybugDB (Cypher) và SQLite (SQL đệ quy)."""
from __future__ import annotations

import importlib.util
import json
import sqlite3
from pathlib import Path

import ladybug as lb

try:
    from graph_utils import (
        doc_do_thi_campus_nx,
        hien_thi_figure,
        khoi_tao_matplotlib,
        ve_panel_tuyen_duong,
    )
except ImportError:
    from src.graph_utils import (
        doc_do_thi_campus_nx,
        hien_thi_figure,
        khoi_tao_matplotlib,
        ve_panel_tuyen_duong,
    )


THU_MUC = Path(__file__).resolve().parent
DUONG_DAN_DB = THU_MUC / "campus_graph.lbdb"

TRUY_VAN_CYPHER = """MATCH (s:SinhVien)-[:HOC]->(m:MonHoc)-[ht:HOC_TAI]->(dich:ToaNha)
WHERE s.ma_sv = $ma_sv AND m.ma_mon = $ma_mon
MATCH p = (dau:ToaNha)-[:LOI_DI* WSHORTEST(met)]-(dich)
WHERE dau.ma = $diem_dau
RETURN s.ma_sv AS ma_sv, s.ten AS ten_sinh_vien,
       m.ten_mon AS ten_mon_hoc, dich.ma AS toa_nha, ht.phong AS phong,
       properties(nodes(p), 'ma') AS lo_trinh,
       properties(rels(p), 'met') AS met_tung_canh,
       list_sum(properties(rels(p), 'met')) AS tong_met"""

TRUY_VAN_SQL = """WITH RECURSIVE lop_hoc AS (
    SELECT s.ma_sv, s.ten AS ten_sinh_vien, m.ten_mon AS ten_mon_hoc,
           t.ma AS toa_nha, ht.phong
    FROM SinhVien AS s
    JOIN HOC AS h      ON h.ma_sv = s.ma_sv
    JOIN MonHoc AS m   ON m.ma_mon = h.ma_mon
    JOIN HOC_TAI AS ht ON ht.ma_mon = m.ma_mon
    JOIN ToaNha AS t   ON t.ma = ht.ma_toa
    WHERE s.ma_sv = :ma_sv AND m.ma_mon = :ma_mon
), canh(nguon, dich, met) AS (
    SELECT nguon, dich, met FROM LOI_DI
    UNION ALL
    SELECT dich, nguon, met FROM LOI_DI
), duong(dinh, lo_trinh, met_tung_canh, tong_met) AS (
    SELECT ma, json_array(ma), json_array(), 0
    FROM ToaNha WHERE ma = :diem_dau
    UNION ALL
    SELECT c.dich, json_insert(d.lo_trinh, '$[#]', c.dich),
           json_insert(d.met_tung_canh, '$[#]', c.met), d.tong_met + c.met
    FROM duong AS d
    JOIN canh AS c ON c.nguon = d.dinh
    WHERE NOT EXISTS (
        SELECT 1 FROM json_each(d.lo_trinh) WHERE value = c.dich
    )
)
SELECT l.ma_sv, l.ten_sinh_vien, l.ten_mon_hoc, l.toa_nha, l.phong,
       d.lo_trinh, d.met_tung_canh, d.tong_met
FROM lop_hoc AS l
JOIN duong AS d ON d.dinh = l.toa_nha
ORDER BY d.tong_met
LIMIT 1;"""


def _tai_module_setup():
    """Nạp dữ liệu mẫu từ 01_setup_db.py để đảm bảo SQLite và LadybugDB dùng chung nguồn."""
    spec = importlib.util.spec_from_file_location("setup_db", THU_MUC / "01_setup_db.py")
    if spec is None or spec.loader is None:
        raise RuntimeError("Không thể nạp tệp src/01_setup_db.py.")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def tao_sqlite_campus() -> sqlite3.Connection:
    """Tạo cơ sở dữ liệu Campus Graph tương ứng trong bộ nhớ SQLite."""
    setup = _tai_module_setup()
    conn = sqlite3.connect(":memory:")
    conn.executescript(
        """
        CREATE TABLE SinhVien(ma_sv TEXT PRIMARY KEY, ten TEXT, lop TEXT);
        CREATE TABLE MonHoc(ma_mon TEXT PRIMARY KEY, ten_mon TEXT, tin_chi INTEGER);
        CREATE TABLE ToaNha(ma TEXT PRIMARY KEY, ten TEXT);
        CREATE TABLE HOC(ma_sv TEXT, ma_mon TEXT, diem REAL);
        CREATE TABLE HOC_TAI(ma_mon TEXT, ma_toa TEXT, phong TEXT);
        CREATE TABLE LOI_DI(nguon TEXT, dich TEXT, met INTEGER);
        """
    )
    conn.executemany("INSERT INTO ToaNha VALUES (?, ?)", setup.TOA_NHA)
    conn.executemany(
        "INSERT INTO MonHoc VALUES (?, ?, ?)",
        [(ma, ten, tc) for ma, ten, tc, _, _ in setup.MON_HOC],
    )
    conn.executemany(
        "INSERT INTO HOC_TAI VALUES (?, ?, ?)",
        [(ma, toa, phong) for ma, _, _, toa, phong in setup.MON_HOC],
    )
    conn.executemany("INSERT INTO SinhVien VALUES (?, ?, ?)", setup.SINH_VIEN)
    conn.executemany(
        "INSERT INTO HOC VALUES (?, ?, ?)",
        [
            (ma_sv, ma_mon, diem)
            for ma_sv, cac_mon in setup.DIEM_THI.items()
            for ma_mon, diem in cac_mon.items()
        ],
    )
    conn.executemany("INSERT INTO LOI_DI VALUES (?, ?, ?)", setup.LOI_DI)
    return conn


def chay_cau6_sqlite(
    conn_sql: sqlite3.Connection, ma_sv: str, ma_mon: str, diem_dau: str
) -> dict:
    """Chạy truy vấn Câu 6 bằng SQL đệ quy trên SQLite."""
    dong = conn_sql.execute(
        TRUY_VAN_SQL,
        {"ma_sv": ma_sv, "ma_mon": ma_mon, "diem_dau": diem_dau},
    ).fetchone()
    if dong is None:
        raise RuntimeError("SQLite không trả về kết quả cho Câu 6.")
    return {
        "ma_sv": dong[0],
        "ten_sinh_vien": dong[1],
        "ten_mon_hoc": dong[2],
        "toa_nha": dong[3],
        "phong": dong[4],
        "lo_trinh": json.loads(dong[5]),
        "met_tung_canh": json.loads(dong[6]),
        "tong_met": int(dong[7]),
    }


def chay_cau6_ladybug(
    conn_lb: lb.Connection, ma_sv: str, ma_mon: str, diem_dau: str
) -> dict:
    """Chạy truy vấn Câu 6 bằng Cypher WSHORTEST trên LadybugDB."""
    ket_qua = conn_lb.execute(
        TRUY_VAN_CYPHER,
        parameters={"ma_sv": ma_sv, "ma_mon": ma_mon, "diem_dau": diem_dau},
    )
    dong = next(iter(ket_qua), None)
    if dong is None:
        raise RuntimeError("LadybugDB không trả về kết quả cho Câu 6.")
    return {
        "ma_sv": dong[0],
        "ten_sinh_vien": dong[1],
        "ten_mon_hoc": dong[2],
        "toa_nha": dong[3],
        "phong": dong[4],
        "lo_trinh": list(dong[5]),
        "met_tung_canh": [int(m) for m in dong[6]],
        "tong_met": int(dong[7]),
    }


def in_ban_ghi(nhan: str, kq: dict) -> None:
    lo_trinh = " -> ".join(kq["lo_trinh"])
    cac_chang = " + ".join(str(m) for m in kq["met_tung_canh"])
    print(f"[{nhan}]")
    print(
        f"  Sinh viên : {kq['ma_sv']} - {kq['ten_sinh_vien']}\n"
        f"  Lớp học   : {kq['ten_mon_hoc']} (Tòa {kq['toa_nha']}, phòng {kq['phong']})\n"
        f"  Lộ trình  : {lo_trinh} ({cac_chang} = {kq['tong_met']} m)"
    )


def main() -> None:
    if not DUONG_DAN_DB.exists():
        raise SystemExit("Chưa có campus_graph.lbdb. Hãy chạy 01_setup_db.py trước.")

    tham_so = {"ma_sv": "SV01", "ma_mon": "LTDT", "diem_dau": "KTX"}
    conn_sql = tao_sqlite_campus()
    db_lb = lb.Database(str(DUONG_DAN_DB), read_only=True)
    conn_lb = lb.Connection(db_lb)
    try:
        kq_lb = chay_cau6_ladybug(conn_lb, **tham_so)
        kq_sql = chay_cau6_sqlite(conn_sql, **tham_so)

        print("Đối chiếu Câu 6 giữa LadybugDB (Cypher) và SQLite (WITH RECURSIVE)")
        print("-" * 68)
        in_ban_ghi("LadybugDB (Cypher)", kq_lb)
        print()
        in_ban_ghi(f"SQLite {sqlite3.sqlite_version} (SQL đệ quy)", kq_sql)
        print()

        if kq_lb != kq_sql:
            raise AssertionError(f"Kết quả không khớp:\nLB={kq_lb}\nSQL={kq_sql}")
        print("Kết luận: Đầu ra giữa LadybugDB (Cypher) và SQLite (SQL) khớp 100%.")

        # Hiển thị trực tiếp sơ đồ tuyến đường & bảng đối chiếu Cypher vs SQL
        plt = khoi_tao_matplotlib()
        do_thi_nx = doc_do_thi_campus_nx(conn_lb)
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.8), facecolor="#f8fafc")
        ax2.set_facecolor("#f8fafc")

        phep = " + ".join(str(m) for m in kq_lb["met_tung_canh"])
        ve_panel_tuyen_duong(
            ax1,
            do_thi_nx,
            kq_lb["lo_trinh"],
            mau_chinh="#7c3aed",
            mau_nen_giua="#ede9fe",
            tieu_de=f"Tuyến đường Câu 6 · {kq_lb['ten_sinh_vien']} (phòng {kq_lb['phong']})",
            nhan_chu_thich=f"{' → '.join(kq_lb['lo_trinh'])} ({phep} = {kq_lb['tong_met']} m)",
        )

        ax2.axis("off")
        ax2.set_title(
            "Bảng đối chiếu đầu ra LadybugDB (Cypher) và SQLite (SQL đệ quy)",
            fontsize=11.8,
            fontweight="bold",
            color="#0f172a",
            pad=10,
        )
        so_dong_cypher = len(TRUY_VAN_CYPHER.strip().splitlines())
        so_dong_sql = len(TRUY_VAN_SQL.strip().splitlines())
        du_lieu_ss = [
            ["Sinh viên", f"{kq_lb['ma_sv']} - {kq_lb['ten_sinh_vien']}", f"{kq_sql['ma_sv']} - {kq_sql['ten_sinh_vien']}"],
            ["Môn học", kq_lb["ten_mon_hoc"], kq_sql["ten_mon_hoc"]],
            ["Tòa / Phòng", f"Tòa {kq_lb['toa_nha']} · {kq_lb['phong']}", f"Tòa {kq_sql['toa_nha']} · {kq_sql['phong']}"],
            ["Lộ trình", " → ".join(kq_lb["lo_trinh"]), " → ".join(kq_sql["lo_trinh"])],
            ["Tổng quãng đường", f"{kq_lb['tong_met']} m ({phep})", f"{kq_sql['tong_met']} m ({phep})"],
            ["Độ dài câu truy vấn", f"{so_dong_cypher} dòng (WSHORTEST)", f"{so_dong_sql} dòng (WITH RECURSIVE)"],
        ]
        tbl = ax2.table(
            cellText=du_lieu_ss,
            colLabels=["Tiêu chí", "LadybugDB (Cypher)", f"SQLite {sqlite3.sqlite_version} (SQL)"],
            loc="center",
            bbox=[0.01, 0.22, 0.98, 0.66],
            cellLoc="center",
        )
        tbl.auto_set_font_size(False)
        tbl.set_fontsize(9.0)
        for (r, c), cell in tbl.get_celld().items():
            cell.set_edgecolor("#cbd5e1")
            if r == 0:
                cell.set_facecolor("#dbeafe")
                cell.set_text_props(weight="bold", color="#1e3a8a")
            elif c == 0:
                cell.set_facecolor("#f1f5f9")
                cell.set_text_props(weight="bold", color="#0f172a")
            else:
                cell.set_facecolor("#ffffff")

        ax2.text(
            0.5,
            0.10,
            "Trạng thái đối chiếu: KHỚP 100% ở mọi trường kết quả.",
            ha="center",
            va="center",
            fontsize=10,
            fontweight="bold",
            color="#065f46",
            transform=ax2.transAxes,
            bbox={"boxstyle": "round,pad=0.45", "fc": "#d1fae5", "ec": "#059669"},
        )

        fig.suptitle(
            "Đối chiếu Câu 6 giữa LadybugDB (Cypher) và SQLite (WITH RECURSIVE)",
            fontsize=14.2,
            fontweight="bold",
            color="#0f172a",
            y=0.98,
        )
        fig.tight_layout(rect=(0.01, 0.04, 0.99, 0.93))
        hien_thi_figure(fig)
    finally:
        conn_lb.close()
        db_lb.close()
        conn_sql.close()


if __name__ == "__main__":
    main()
