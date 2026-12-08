"""Phân tích bậc đỉnh, tính liên thông và mô phỏng đóng lối đi trên Campus Graph."""
from __future__ import annotations

import heapq
import math
from collections import defaultdict, deque
from pathlib import Path

import ladybug as lb


THU_MUC = Path(__file__).resolve().parent
DUONG_DAN_DB = THU_MUC / "campus_graph.lbdb"
LOI_DI_DONG = ("CT", "TV")


def duong_di_ngan_nhat(
    do_thi: dict[str, list[tuple[str, int]]],
    diem_dau: str,
    diem_cuoi: str,
) -> tuple[int, list[str]]:
    """Dijkstra dùng heapq; trả về tổng trọng số và danh sách đỉnh."""
    khoang_cach = {diem_dau: 0}
    truoc: dict[str, str] = {}
    hang_doi = [(0, diem_dau)]

    while hang_doi:
        khoang_cach_hien_tai, dinh = heapq.heappop(hang_doi)
        if khoang_cach_hien_tai != khoang_cach[dinh]:
            continue
        if dinh == diem_cuoi:
            break
        for lang_gieng, trong_so in do_thi.get(dinh, []):
            khoang_cach_moi = khoang_cach_hien_tai + trong_so
            if khoang_cach_moi < khoang_cach.get(lang_gieng, math.inf):
                khoang_cach[lang_gieng] = khoang_cach_moi
                truoc[lang_gieng] = dinh
                heapq.heappush(hang_doi, (khoang_cach_moi, lang_gieng))

    if diem_cuoi not in khoang_cach:
        raise ValueError(f"Không tìm thấy đường đi từ {diem_dau} đến {diem_cuoi}.")

    lo_trinh = [diem_cuoi]
    while lo_trinh[-1] != diem_dau:
        lo_trinh.append(truoc[lo_trinh[-1]])
    lo_trinh.reverse()
    return khoang_cach[diem_cuoi], lo_trinh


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


def truy_van_wshortest_sau_khi_dong(
    cac_dinh: list[str],
    cac_canh: list[tuple[str, str, int]],
    loi_di_dong: tuple[str, str],
    diem_dau: str,
    diem_cuoi: str,
) -> tuple[int, list[str]] | None:
    """Chạy WSHORTEST trên bản sao LadybugDB :memory: sau khi loại một lối đi."""
    db_tam = lb.Database(":memory:")
    conn_tam = lb.Connection(db_tam)
    try:
        conn_tam.execute("CREATE NODE TABLE ToaNha(ma STRING PRIMARY KEY)")
        conn_tam.execute("CREATE REL TABLE LOI_DI(FROM ToaNha TO ToaNha, met INT64)")
        conn_tam.execute(
            "UNWIND $danh_sach AS ma CREATE (:ToaNha {ma: ma})",
            parameters={"danh_sach": cac_dinh},
        )
        canh_con_lai = [
            {"dau": dau, "cuoi": cuoi, "met": met}
            for dau, cuoi, met in cac_canh
            if {dau, cuoi} != set(loi_di_dong)
        ]
        conn_tam.execute(
            "UNWIND $danh_sach AS item "
            "MATCH (a:ToaNha {ma: item.dau}), (b:ToaNha {ma: item.cuoi}) "
            "CREATE (a)-[:LOI_DI {met: item.met}]->(b)",
            parameters={"danh_sach": canh_con_lai},
        )
        ket_qua = conn_tam.execute(
            """MATCH p = (a:ToaNha)-[:LOI_DI* WSHORTEST(met)]-(b:ToaNha)
            WHERE a.ma = $diem_dau AND b.ma = $diem_cuoi
            RETURN properties(nodes(p), 'ma') AS lo_trinh,
                   list_sum(properties(rels(p), 'met')) AS tong_met""",
            parameters={"diem_dau": diem_dau, "diem_cuoi": diem_cuoi},
        )
        dong = next(iter(ket_qua), None)
        if dong is None:
            return None
        lo_trinh, tong_met = dong
        return int(tong_met), list(lo_trinh)
    finally:
        conn_tam.close()
        db_tam.close()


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
        print("\n--- Bài toán mở rộng 2: điểm nghẽn kết nối ---")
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
            cac_dinh, cac_canh, LOI_DI_DONG, diem_dau, diem_cuoi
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
            f"{LOI_DI_DONG[0]}-{LOI_DI_DONG[1]} (LadybugDB WSHORTEST) ---"
        )
        print(
            f"Trước khi đóng: {' -> '.join(lo_trinh_goc)} "
            f"({tong_met_goc} m)"
        )
        if ket_qua_ladybug_moi is None:
            print("Sau khi đóng: không còn đường đi.")
        else:
            tong_met_moi, lo_trinh_moi = ket_qua_ladybug_moi
            print(
                f"Sau khi đóng: {' -> '.join(lo_trinh_moi)} "
                f"({tong_met_moi} m; tăng {tong_met_moi - int(tong_met_goc)} m)"
            )
        print(
            "Mô phỏng thực hiện trên bản sao LadybugDB :memory: (đối chiếu khớp với "
            "Dijkstra Python); database gốc không đổi."
        )
    finally:
        conn.close()
        db.close()


def main() -> None:
    phan_tich_campus()


if __name__ == "__main__":
    main()
