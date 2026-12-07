"""Analyze building connectivity and route changes in the Campus Graph."""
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

        bac = {dinh: 0 for dinh in cac_dinh}
        do_thi: dict[str, list[tuple[str, int]]] = defaultdict(list)
        for dau, cuoi, trong_so in cac_canh:
            bac[dau] += 1
            bac[cuoi] += 1
            do_thi[dau].append((cuoi, trong_so))
            do_thi[cuoi].append((dau, trong_so))

        print("\n--- Bài toán mở rộng 1: bậc và vai trò của tòa nhà ---")
        for dinh, so_bac in sorted(bac.items(), key=lambda item: (-item[1], item[0])):
            print(
                f"{dinh}: bậc {so_bac}, "
                f"bậc chuẩn hóa {so_bac / max(1, len(cac_dinh) - 1):.3f}"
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

        do_thi_sau_khi_dong = {
            dinh: [
                (lang_gieng, trong_so)
                for lang_gieng, trong_so in ke
                if {dinh, lang_gieng} != set(LOI_DI_DONG)
            ]
            for dinh, ke in do_thi.items()
        }
        try:
            tong_met_moi, lo_trinh_moi = duong_di_ngan_nhat(
                do_thi_sau_khi_dong, diem_dau, diem_cuoi
            )
        except ValueError:
            tong_met_moi, lo_trinh_moi = None, []

        print("\n--- Bài toán mở rộng 3: mô phỏng đóng lối đi CT-TV ---")
        print(
            f"Trước khi đóng: {' -> '.join(lo_trinh_goc)} "
            f"({tong_met_goc} m)"
        )
        if tong_met_moi is None:
            print("Sau khi đóng: không còn đường đi.")
        else:
            print(
                f"Sau khi đóng: {' -> '.join(lo_trinh_moi)} "
                f"({tong_met_moi} m; tăng {tong_met_moi - int(tong_met_goc)} m)"
            )
        print("Mô phỏng chỉ loại lối đi khỏi bản sao trong bộ nhớ; database gốc không đổi.")
    finally:
        conn.close()
        db.close()


def main() -> None:
    phan_tich_campus()


if __name__ == "__main__":
    main()
