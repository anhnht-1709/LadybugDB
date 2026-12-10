"""Chạy các truy vấn đồ thị trên LadybugDB và hiển thị đáp án trực tiếp bằng NetworkX.

Script đọc trực tiếp dữ liệu từ src/campus_graph.lbdb, thực thi các truy vấn Cypher
(bậc đỉnh, SHORTEST, WSHORTEST, Câu 6 và mô phỏng đóng lối đi) rồi vẽ và hiển thị
4 sơ đồ kết quả lên màn hình bằng NetworkX + Matplotlib (không tạo hay lưu tệp ảnh).

Cách chạy:
    python src/07_render_figures.py                  # mặc định KTX -> C và đóng CT-TV
    python src/07_render_figures.py --from TD --to C # đổi cặp đỉnh cho SHORTEST & WSHORTEST
    python src/07_render_figures.py --no-show        # chỉ chạy truy vấn, không mở cửa sổ
"""

from __future__ import annotations

import argparse
from pathlib import Path

import ladybug as lb

try:
    from graph_utils import (
        doc_do_thi_campus_nx,
        hien_thi_figure,
        khoi_tao_matplotlib,
        ve_panel_campus,
        ve_panel_dong_loi_di,
        ve_panel_so_sanh_hai_tuyen,
        ve_panel_tuyen_duong,
    )
except ImportError:
    from src.graph_utils import (
        doc_do_thi_campus_nx,
        hien_thi_figure,
        khoi_tao_matplotlib,
        ve_panel_campus,
        ve_panel_dong_loi_di,
        ve_panel_so_sanh_hai_tuyen,
        ve_panel_tuyen_duong,
    )

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "src" / "campus_graph.lbdb"
LOI_DI_DONG_MAC_DINH = ("CT", "TV")


def truy_van_bac_dinh(conn: lb.Connection) -> tuple[dict[str, int], int, int]:
    """Đọc bậc từng tòa nhà và kiểm chứng định lý bắt tay trực tiếp bằng Cypher."""
    bac_dinh: dict[str, int] = {}
    for ma, bac in conn.execute(
        """MATCH (t:ToaNha)
        OPTIONAL MATCH (t)-[r:LOI_DI]-(:ToaNha)
        RETURN t.ma, COUNT(r)"""
    ):
        bac_dinh[str(ma)] = int(bac)
    so_canh = int(next(iter(conn.execute("MATCH ()-[r:LOI_DI]->() RETURN COUNT(r)")))[0])
    return bac_dinh, sum(bac_dinh.values()), so_canh


def chay_shortest(conn: lb.Connection, diem_dau: str, diem_cuoi: str) -> dict:
    """Chạy truy vấn SHORTEST (BFS – ít cạnh nhất) trên LadybugDB."""
    dong = next(
        iter(
            conn.execute(
                """MATCH p = (dau:ToaNha)-[:LOI_DI* SHORTEST 1..7]-(cuoi:ToaNha)
                WHERE dau.ma = $diem_dau AND cuoi.ma = $diem_cuoi
                RETURN properties(nodes(p), 'ma') AS lo_trinh,
                       length(p) AS so_canh,
                       properties(rels(p), 'met') AS met_tung_canh,
                       list_sum(properties(rels(p), 'met')) AS tong_met""",
                parameters={"diem_dau": diem_dau, "diem_cuoi": diem_cuoi},
            )
        ),
        None,
    )
    if dong is None:
        raise ValueError(f"Không tìm thấy đường SHORTEST từ {diem_dau} đến {diem_cuoi}.")
    lo_trinh, so_canh, met_tung_canh, tong_met = dong
    return {
        "lo_trinh": list(lo_trinh),
        "so_canh": int(so_canh),
        "met_tung_canh": [int(m) for m in met_tung_canh],
        "tong_met": int(tong_met),
    }


def chay_wshortest(conn: lb.Connection, diem_dau: str, diem_cuoi: str) -> dict:
    """Chạy truy vấn WSHORTEST(met) (Dijkstra – tổng mét nhỏ nhất) trên LadybugDB."""
    dong = next(
        iter(
            conn.execute(
                """MATCH p = (dau:ToaNha)-[:LOI_DI* WSHORTEST(met)]-(cuoi:ToaNha)
                WHERE dau.ma = $diem_dau AND cuoi.ma = $diem_cuoi
                RETURN properties(nodes(p), 'ma') AS lo_trinh,
                       length(p) AS so_canh,
                       properties(rels(p), 'met') AS met_tung_canh,
                       list_sum(properties(rels(p), 'met')) AS tong_met""",
                parameters={"diem_dau": diem_dau, "diem_cuoi": diem_cuoi},
            )
        ),
        None,
    )
    if dong is None:
        raise ValueError(f"Không tìm thấy đường WSHORTEST từ {diem_dau} đến {diem_cuoi}.")
    lo_trinh, so_canh, met_tung_canh, tong_met = dong
    return {
        "lo_trinh": list(lo_trinh),
        "so_canh": int(so_canh),
        "met_tung_canh": [int(m) for m in met_tung_canh],
        "tong_met": int(tong_met),
    }


def chay_cau6_wshortest(
    conn: lb.Connection, ma_sv: str = "SV01", ma_mon: str = "LTDT", diem_dau: str = "KTX"
) -> dict:
    """Chạy truy vấn Câu 6 (SinhVien -> MonHoc -> ToaNha + WSHORTEST) trên LadybugDB."""
    dong = next(
        iter(
            conn.execute(
                """MATCH (s:SinhVien)-[:HOC]->(m:MonHoc)-[ht:HOC_TAI]->(dich:ToaNha)
                WHERE s.ma_sv = $ma_sv AND m.ma_mon = $ma_mon
                MATCH p = (dau:ToaNha)-[:LOI_DI* WSHORTEST(met)]-(dich)
                WHERE dau.ma = $diem_dau
                RETURN s.ten, m.ten_mon, dich.ma, ht.phong,
                       properties(nodes(p), 'ma'),
                       length(p),
                       properties(rels(p), 'met'),
                       list_sum(properties(rels(p), 'met'))""",
                parameters={"ma_sv": ma_sv, "ma_mon": ma_mon, "diem_dau": diem_dau},
            )
        ),
        None,
    )
    if dong is None:
        raise ValueError(f"Không tìm thấy lộ trình Câu 6 cho {ma_sv} - {ma_mon}.")
    ten_sv, ten_mon, toa_nha, phong, lo_trinh, so_canh, met_tung_canh, tong_met = dong
    return {
        "ma_sv": ma_sv,
        "ten_sv": ten_sv,
        "ten_mon": ten_mon,
        "toa_nha": toa_nha,
        "phong": phong,
        "lo_trinh": list(lo_trinh),
        "so_canh": int(so_canh),
        "met_tung_canh": [int(m) for m in met_tung_canh],
        "tong_met": int(tong_met),
    }


def chay_dong_loi_di(
    conn: lb.Connection, loi_di_dong: tuple[str, str], diem_dau: str, diem_cuoi: str
) -> tuple[list[str], int] | None:
    """Chạy WSHORTEST bỏ qua một lối đi bằng bộ lọc đệ quy Cypher trên DB mở chỉ đọc."""
    dau_dong, cuoi_dong = loi_di_dong
    dong_id = next(
        iter(
            conn.execute(
                """MATCH (a:ToaNha)-[r:LOI_DI]-(b:ToaNha)
                WHERE a.ma = $dau AND b.ma = $cuoi
                RETURN offset(id(r))""",
                parameters={"dau": dau_dong, "cuoi": cuoi_dong},
            )
        ),
        None,
    )
    if dong_id is None:
        raise ValueError(f"Không tìm thấy lối đi {dau_dong}-{cuoi_dong}.")
    offset_dong = int(dong_id[0])

    dong = next(
        iter(
            conn.execute(
                """MATCH p = (a:ToaNha)-[:LOI_DI* WSHORTEST(met) (r, n |
                    WHERE offset(id(r)) <> $offset_dong)]-(b:ToaNha)
                WHERE a.ma = $diem_dau AND b.ma = $diem_cuoi
                RETURN properties(nodes(p), 'ma'),
                       list_sum(properties(rels(p), 'met'))""",
                parameters={
                    "offset_dong": offset_dong,
                    "diem_dau": diem_dau,
                    "diem_cuoi": diem_cuoi,
                },
            )
        ),
        None,
    )
    if dong is None:
        return None
    return list(dong[0]), int(dong[1])


def hien_thi_toan_bo_so_do(diem_dau: str = "KTX", diem_cuoi: str = "C") -> None:
    """Đọc đồ thị từ LadybugDB, chạy toàn bộ truy vấn và hiển thị 4 sơ đồ NetworkX."""
    if not DB_PATH.exists():
        raise SystemExit("Chưa có campus_graph.lbdb. Hãy chạy src/01_setup_db.py trước.")

    db = lb.Database(str(DB_PATH), read_only=True)
    conn = lb.Connection(db)
    try:
        do_thi = doc_do_thi_campus_nx(conn)
        bac_dinh, tong_bac, so_canh = truy_van_bac_dinh(conn)
        kq_shortest = chay_shortest(conn, diem_dau, diem_cuoi)
        kq_wshortest = chay_wshortest(conn, diem_dau, diem_cuoi)
        kq_cau6 = chay_cau6_wshortest(conn)
        kq_sau_dong = chay_dong_loi_di(conn, LOI_DI_DONG_MAC_DINH, diem_dau, diem_cuoi)
    finally:
        conn.close()
        db.close()

    print(f"Định lý bắt tay (Cypher): tổng bậc = {tong_bac} = 2 x {so_canh} cạnh")
    print(
        f"SHORTEST  ({diem_dau} -> {diem_cuoi}): "
        f"{' -> '.join(kq_shortest['lo_trinh'])} "
        f"({kq_shortest['so_canh']} cạnh, {kq_shortest['tong_met']} m)"
    )
    print(
        f"WSHORTEST ({diem_dau} -> {diem_cuoi}): "
        f"{' -> '.join(kq_wshortest['lo_trinh'])} "
        f"({kq_wshortest['so_canh']} cạnh, {kq_wshortest['tong_met']} m)"
    )
    print(
        f"Câu 6     ({kq_cau6['ma_sv']} -> {kq_cau6['phong']}): "
        f"{' -> '.join(kq_cau6['lo_trinh'])} "
        f"({kq_cau6['so_canh']} cạnh, {kq_cau6['tong_met']} m)"
    )
    if kq_sau_dong is not None:
        lo_trinh_moi, tong_moi = kq_sau_dong
        print(
            f"Đóng {LOI_DI_DONG_MAC_DINH[0]}-{LOI_DI_DONG_MAC_DINH[1]} ({diem_dau} -> {diem_cuoi}): "
            f"{' -> '.join(lo_trinh_moi)} ({tong_moi} m)"
        )

    plt = khoi_tao_matplotlib()
    fig, axes = plt.subplots(2, 2, figsize=(13.6, 8.4), facecolor="#f8fafc")

    ve_panel_campus(
        axes[0, 0],
        do_thi,
        tieu_de="Campus Graph & bậc đỉnh (truy vấn Cypher)",
        bac_dinh=bac_dinh,
        chu_thich_duoi=f"Định lý bắt tay: tổng bậc = {tong_bac} = 2 × {so_canh} cạnh (đồ thị 2-liên thông)",
    )
    ve_panel_so_sanh_hai_tuyen(
        axes[0, 1],
        do_thi,
        kq_shortest,
        kq_wshortest,
        diem_dau=diem_dau,
        diem_cuoi=diem_cuoi,
    )
    phep_c6 = " + ".join(str(m) for m in kq_cau6["met_tung_canh"])
    ve_panel_tuyen_duong(
        axes[1, 0],
        do_thi,
        kq_cau6["lo_trinh"],
        mau_chinh="#7c3aed",
        mau_nen_giua="#ede9fe",
        tieu_de=f"Câu 6 · {kq_cau6['ten_sv']} đến lớp {kq_cau6['ten_mon']} (phòng {kq_cau6['phong']})",
        nhan_chu_thich=f"WSHORTEST: {' → '.join(kq_cau6['lo_trinh'])} ({kq_cau6['so_canh']} cạnh · {phep_c6} = {kq_cau6['tong_met']} m)",
    )
    ve_panel_dong_loi_di(
        axes[1, 1],
        do_thi,
        loi_di_dong=LOI_DI_DONG_MAC_DINH,
        lo_trinh_goc=kq_wshortest["lo_trinh"],
        tong_goc=kq_wshortest["tong_met"],
        lo_trinh_moi=kq_sau_dong[0] if kq_sau_dong else None,
        tong_moi=kq_sau_dong[1] if kq_sau_dong else None,
    )

    fig.suptitle(
        "Tổng hợp kết quả truy vấn đồ thị trên LadybugDB",
        fontsize=13.5,
        fontweight="bold",
        color="#0f172a",
        y=0.985,
    )
    fig.tight_layout(rect=(0.01, 0.04, 0.99, 0.945), h_pad=2.6, w_pad=1.6)
    hien_thi_figure(fig)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Chạy truy vấn trên LadybugDB và hiển thị đáp án trực tiếp bằng NetworkX."
    )
    parser.add_argument("--from", dest="diem_dau", default="KTX", help="Mã tòa nhà xuất phát (mặc định: KTX)")
    parser.add_argument("--to", dest="diem_cuoi", default="C", help="Mã tòa nhà đích (mặc định: C)")
    parser.add_argument("--no-show", action="store_true", help="Chỉ chạy truy vấn, không mở cửa sổ hiển thị")
    args = parser.parse_args()

    hien_thi_toan_bo_so_do(diem_dau=args.diem_dau, diem_cuoi=args.diem_cuoi)


if __name__ == "__main__":
    main()
