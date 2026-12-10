"""Phân tích bậc đỉnh, tính liên thông và mô phỏng đóng lối đi trên Campus Graph."""
from __future__ import annotations

from collections import defaultdict, deque
from pathlib import Path

import ladybug as lb

try:
    from graph_utils import (
        doc_do_thi_campus_nx,
        duong_di_ngan_nhat,
        hien_thi_figure,
        khoi_tao_matplotlib,
        ve_panel_campus,
        ve_panel_dong_loi_di,
    )
except ImportError:
    from src.graph_utils import (
        doc_do_thi_campus_nx,
        duong_di_ngan_nhat,
        hien_thi_figure,
        khoi_tao_matplotlib,
        ve_panel_campus,
        ve_panel_dong_loi_di,
    )


THU_MUC = Path(__file__).resolve().parent
DUONG_DAN_DB = THU_MUC / "campus_graph.lbdb"
LOI_DI_DONG = ("CT", "TV")


def so_thanh_phan(
    cac_dinh: list[str],
    cac_canh: list[tuple[str, str, int]],
    bo_dinh: str | None = None,
    bo_canh: tuple[str, str] | None = None,
) -> int:
    """Đếm thành phần liên thông khi bỏ tùy chọn một đỉnh hoặc một lối đi."""
    ke: dict[str, set[str]] = {dinh: set() for dinh in cac_dinh if dinh != bo_dinh}
    for dau, cuoi, _ in cac_canh:
        if dau == bo_dinh or cuoi == bo_dinh:
            continue
        if bo_canh is not None and {dau, cuoi} == set(bo_canh):
            continue
        ke[dau].add(cuoi)
        ke[cuoi].add(dau)

    da_tham = set()
    so_tp = 0
    for dinh in ke:
        if dinh in da_tham:
            continue
        so_tp += 1
        hang_doi = deque([dinh])
        da_tham.add(dinh)
        while hang_doi:
            hien_tai = hang_doi.popleft()
            for lang_gieng in ke[hien_tai] - da_tham:
                da_tham.add(lang_gieng)
                hang_doi.append(lang_gieng)
    return so_tp


def doc_do_thi_campus(
    conn: lb.Connection,
) -> tuple[list[str], list[tuple[str, str, int]]]:
    cac_dinh = [
        dong[0]
        for dong in conn.execute("MATCH (t:ToaNha) RETURN t.ma ORDER BY t.ma")
    ]
    cac_canh = [
        (dong[0], dong[1], int(dong[2]))
        for dong in conn.execute(
            "MATCH (a:ToaNha)-[r:LOI_DI]->(b:ToaNha) "
            "RETURN a.ma, b.ma, r.met"
        )
    ]
    return cac_dinh, cac_canh


def truy_van_bac_dinh_ladybug(
    conn: lb.Connection,
) -> list[tuple[str, str, int]]:
    """Tính bậc của từng tòa nhà trực tiếp bằng truy vấn Cypher trên LadybugDB."""
    ket_qua = conn.execute(
        """MATCH (t:ToaNha)
        OPTIONAL MATCH (t)-[r:LOI_DI]-(:ToaNha)
        RETURN t.ma AS ma, t.ten AS ten, COUNT(r) AS bac
        ORDER BY bac DESC, ma"""
    )
    return [(dong[0], dong[1], int(dong[2])) for dong in ket_qua]


def kiem_tra_dinh_ly_bat_tay(conn: lb.Connection) -> tuple[int, int]:
    """Kiểm chứng định lý bắt tay (tổng bậc = 2 * |E|) trực tiếp bằng Cypher."""
    tong_bac = int(
        next(
            iter(
                conn.execute(
                    """MATCH (t:ToaNha)
                    OPTIONAL MATCH (t)-[r:LOI_DI]-(:ToaNha)
                    WITH t.ma AS ma, COUNT(r) AS bac
                    RETURN SUM(bac) AS tong_bac"""
                )
            )
        )[0]
    )
    so_canh = int(
        next(
            iter(
                conn.execute(
                    "MATCH (:ToaNha)-[r:LOI_DI]->(:ToaNha) RETURN COUNT(r)"
                )
            )
        )[0]
    )
    if tong_bac != 2 * so_canh:
        raise RuntimeError(
            f"Vi phạm định lý bắt tay: tổng bậc = {tong_bac}, 2*|E| = {2 * so_canh}."
        )
    return tong_bac, so_canh


def truy_van_wshortest_sau_khi_dong(
    conn: lb.Connection,
    loi_di_dong: tuple[str, str],
    diem_dau: str,
    diem_cuoi: str,
) -> tuple[int, list[str]] | None:
    """Chạy WSHORTEST với bộ lọc đệ quy Cypher loại đúng cạnh bị đóng (không sửa DB)."""
    dong_canh = next(
        iter(
            conn.execute(
                """MATCH (a:ToaNha)-[r:LOI_DI]-(b:ToaNha)
                WHERE a.ma = $dau AND b.ma = $cuoi
                RETURN offset(id(r))""",
                parameters={"dau": loi_di_dong[0], "cuoi": loi_di_dong[1]},
            )
        ),
        None,
    )
    if dong_canh is None:
        raise ValueError(f"Không tìm thấy lối đi {loi_di_dong[0]}-{loi_di_dong[1]}.")
    offset_dong = int(dong_canh[0])

    ket_qua = conn.execute(
        """MATCH p = (a:ToaNha)-[:LOI_DI* WSHORTEST(met)
            (r, n | WHERE offset(id(r)) <> $offset_dong)]-(b:ToaNha)
        WHERE a.ma = $diem_dau AND b.ma = $diem_cuoi
        RETURN properties(nodes(p), 'ma') AS lo_trinh,
               list_sum(properties(rels(p), 'met')) AS tong_met""",
        parameters={
            "offset_dong": offset_dong,
            "diem_dau": diem_dau,
            "diem_cuoi": diem_cuoi,
        },
    )
    dong = next(iter(ket_qua), None)
    if dong is None:
        return None
    lo_trinh, tong_met = dong
    return int(tong_met), list(lo_trinh)


def phan_tich_campus() -> None:
    if not DUONG_DAN_DB.exists():
        raise SystemExit(
            "Chưa có campus_graph.lbdb. Hãy chạy 01_setup_db.py trước."
        )

    db = lb.Database(str(DUONG_DAN_DB), read_only=True)
    conn = lb.Connection(db)
    try:
        cac_dinh, cac_canh = doc_do_thi_campus(conn)
        if not cac_dinh:
            raise RuntimeError("Campus Graph không có tòa nhà nào để phân tích.")

        do_thi: dict[str, list[tuple[str, int]]] = defaultdict(list)
        for dau, cuoi, trong_so in cac_canh:
            do_thi[dau].append((cuoi, trong_so))
            do_thi[cuoi].append((dau, trong_so))

        bang_bac = truy_van_bac_dinh_ladybug(conn)
        bac_lon_nhat = max(so_bac for _, _, so_bac in bang_bac)
        bac_nho_nhat = min(so_bac for _, _, so_bac in bang_bac)

        print("\n--- Bài toán mở rộng 1: bậc và vai trò của tòa nhà (truy vấn Cypher) ---")
        for ma, ten, so_bac in bang_bac:
            if so_bac == bac_lon_nhat:
                vai_tro = "nút trung tâm"
            elif so_bac == bac_nho_nhat:
                vai_tro = "nút biên"
            else:
                vai_tro = "nút trung gian"
            print(
                f"{ma:<3} ({ten}): bậc {so_bac}, "
                f"bậc chuẩn hóa {so_bac / max(1, len(cac_dinh) - 1):.3f} -> {vai_tro}"
            )

        tong_bac, so_canh = kiem_tra_dinh_ly_bat_tay(conn)
        print(
            f"Kiểm chứng định lý bắt tay (Cypher): tổng bậc = {tong_bac} "
            f"= 2 x {so_canh} cạnh."
        )

        tp_goc = so_thanh_phan(cac_dinh, cac_canh)
        nut_that = [
            dinh
            for dinh in cac_dinh
            if so_thanh_phan(cac_dinh, cac_canh, bo_dinh=dinh) > tp_goc
        ]
        cau_noi = [
            (dau, cuoi)
            for dau, cuoi, _ in cac_canh
            if so_thanh_phan(
                cac_dinh, cac_canh, bo_canh=(dau, cuoi)
            ) > tp_goc
        ]
        print("\n--- Bài toán mở rộng 2: điểm nghẽn kết nối (BFS kiểm tra trên Python) ---")
        print(f"Số thành phần liên thông ban đầu: {tp_goc}")
        print(f"Đỉnh khớp: {', '.join(nut_that) if nut_that else 'không có'}")
        print(
            "Cầu (lối đi mà khi đóng sẽ chia tách mạng): "
            f"{', '.join(f'{dau}-{cuoi}' for dau, cuoi in cau_noi) if cau_noi else 'không có'}"
        )
        if not nut_that and not cau_noi and tp_goc == 1:
            print(
                "Nhận xét: Campus Graph là đồ thị 2-liên thông — đóng 1 tòa nhà "
                "hoặc 1 lối đi bất kỳ đều không làm chia cắt khuôn viên."
            )

        diem_dau, diem_cuoi = "KTX", "C"
        truy_van_campus = conn.execute(
            """MATCH p = (a:ToaNha)-[:LOI_DI* WSHORTEST(met)]-(b:ToaNha)
            WHERE a.ma = $diem_dau AND b.ma = $diem_cuoi
            RETURN properties(nodes(p), 'ma') AS lo_trinh,
                   list_sum(properties(rels(p), 'met')) AS tong_met""",
            parameters={"diem_dau": diem_dau, "diem_cuoi": diem_cuoi},
        )
        dong_goc = next(iter(truy_van_campus), None)
        if dong_goc is None:
            raise RuntimeError("Không tìm thấy lộ trình ban đầu KTX -> C.")
        lo_trinh_goc, tong_met_goc = dong_goc
        tong_python_goc, _ = duong_di_ngan_nhat(
            do_thi, diem_dau, diem_cuoi
        )
        if int(tong_met_goc) != tong_python_goc:
            raise RuntimeError(
                "Kết quả đường đi của LadybugDB và Python trên Campus Graph "
                f"không khớp ({tong_met_goc} != {tong_python_goc})."
            )

        ket_qua_ladybug_moi = truy_van_wshortest_sau_khi_dong(
            conn, LOI_DI_DONG, diem_dau, diem_cuoi
        )
        do_thi_sau_khi_dong = {
            dinh: [
                (lang_gieng, trong_so)
                for lang_gieng, trong_so in ke
                if {dinh, lang_gieng} != set(LOI_DI_DONG)
            ]
            for dinh, ke in do_thi.items()
        }
        try:
            tong_python_moi, _ = duong_di_ngan_nhat(
                do_thi_sau_khi_dong, diem_dau, diem_cuoi
            )
        except ValueError:
            tong_python_moi = None

        if (ket_qua_ladybug_moi is None) != (tong_python_moi is None) or (
            ket_qua_ladybug_moi is not None
            and ket_qua_ladybug_moi[0] != tong_python_moi
        ):
            raise RuntimeError(
                "Kết quả sau khi đóng lối đi giữa LadybugDB và Python không khớp."
            )

        print(
            f"\n--- Bài toán mở rộng 3: mô phỏng đóng lối đi "
            f"{LOI_DI_DONG[0]}-{LOI_DI_DONG[1]} (lọc đệ quy Cypher WSHORTEST) ---"
        )
        print(
            f"Trước khi đóng: {' -> '.join(lo_trinh_goc)} "
            f"({tong_met_goc} m)"
        )
        if ket_qua_ladybug_moi is None:
            print("Sau khi đóng: không còn đường đi.")
        else:
            tong_met_moi, lo_trinh_moi = ket_qua_ladybug_moi
            tang_met = tong_met_moi - int(tong_met_goc)
            tang_phan_tram = (tang_met / int(tong_met_goc)) * 100
            print(
                f"Sau khi đóng: {' -> '.join(lo_trinh_moi)} "
                f"({tong_met_moi} m; tăng {tang_met} m, +{tang_phan_tram:.1f}%)"
            )
        print(
            "Mô phỏng lọc trực tiếp bằng Cypher trên database mở chỉ đọc "
            "(đối chiếu khớp với Dijkstra Python); dữ liệu gốc không đổi."
        )

        # Vẽ trực tiếp 2 sơ đồ NetworkX từ kết quả phân tích trên LadybugDB
        plt = khoi_tao_matplotlib()
        do_thi_nx = doc_do_thi_campus_nx(conn)
        bac_dict = {ma: bac for ma, _, bac in bang_bac}

        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.8), facecolor="#f8fafc")
        ve_panel_campus(
            ax1,
            do_thi_nx,
            tieu_de="Bậc đỉnh, vai trò tòa nhà & tính 2-liên thông (Cypher)",
            bac_dinh=bac_dict,
            chu_thich_duoi=(
                f"Định lý bắt tay: tổng bậc = {tong_bac} = 2 × {so_canh} cạnh · "
                f"Đỉnh khớp: {len(nut_that)} · Cầu: {len(cau_noi)} (2-liên thông)"
            ),
        )
        ve_panel_dong_loi_di(
            ax2,
            do_thi_nx,
            loi_di_dong=LOI_DI_DONG,
            lo_trinh_goc=list(lo_trinh_goc),
            tong_goc=int(tong_met_goc),
            lo_trinh_moi=ket_qua_ladybug_moi[1] if ket_qua_ladybug_moi else None,
            tong_moi=ket_qua_ladybug_moi[0] if ket_qua_ladybug_moi else None,
        )
        fig.suptitle(
            "Kết quả phân tích mở rộng Campus Graph trên LadybugDB",
            fontsize=13.5,
            fontweight="bold",
            color="#0f172a",
            y=0.98,
        )
        fig.tight_layout(rect=(0.01, 0.08, 0.99, 0.92), w_pad=1.6)
        hien_thi_figure(fig)
    finally:
        conn.close()
        db.close()


def main() -> None:
    phan_tich_campus()


if __name__ == "__main__":
    main()
