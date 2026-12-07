"""Benchmark shortest paths with LadybugDB and Python."""
import csv
import heapq
import math
import statistics
import time
from collections import defaultdict
from pathlib import Path

import ladybug as lb


THU_MUC = Path(__file__).resolve().parent
DUONG_DAN_CSV = THU_MUC / "benchmark_results.csv"
DUONG_DAN_BIEU_DO = THU_MUC.parent / "images" / "benchmark_comparison.svg"
QUY_MO_DO_THI = (100, 1_000, 5_000, 10_000)
SO_LAN_DO = 5


def tao_do_thi_tong_hop(so_dinh: int) -> list[tuple[int, int, int]]:
    """Tạo đồ thị vô hướng liên thông, thưa và có trọng số xác định."""
    canh = [
        (dinh, dinh + 1, 10 + dinh % 5)
        for dinh in range(so_dinh - 1)
    ]
    buoc_nhay = max(2, so_dinh // 10)
    canh.extend(
        (dinh, min(dinh + buoc_nhay, so_dinh - 1), 1)
        for dinh in range(0, so_dinh - 1, buoc_nhay)
    )
    return canh


def duong_di_ngan_nhat(
    do_thi: dict[int, list[tuple[int, int]]],
    diem_dau: int,
    diem_cuoi: int,
) -> tuple[int, list[int]]:
    """Dijkstra dùng heapq; trả về tổng trọng số và danh sách đỉnh."""
    khoang_cach = {diem_dau: 0}
    truoc: dict[int, int] = {}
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


def tao_do_thi_ladybug(
    so_dinh: int, cac_canh: list[tuple[int, int, int]]
) -> tuple[lb.Database, lb.Connection]:
    """Tạo đồ thị benchmark trong DB bộ nhớ; thời gian nạp không tính vào đo."""
    db = lb.Database(":memory:")
    conn = lb.Connection(db)
    conn.execute("CREATE NODE TABLE Dinh(ma STRING PRIMARY KEY)")
    conn.execute("CREATE REL TABLE LOI_DI(FROM Dinh TO Dinh, met INT64)")
    conn.execute(
        "UNWIND $danh_sach AS item CREATE (:Dinh {ma: item.ma})",
        parameters={"danh_sach": [{"ma": str(dinh)} for dinh in range(so_dinh)]},
    )
    conn.execute(
        "UNWIND $danh_sach AS item "
        "MATCH (a:Dinh {ma: item.dau}), (b:Dinh {ma: item.cuoi}) "
        "CREATE (a)-[:LOI_DI {met: item.met}]->(b)",
        parameters={
            "danh_sach": [
                {"dau": str(dau), "cuoi": str(cuoi), "met": met}
                for dau, cuoi, met in cac_canh
            ]
        },
    )
    return db, conn


def do_thoi_gian_trung_vi(ham, so_lan: int) -> float:
    """Chạy một lần làm nóng rồi trả về thời gian trung vị tính bằng ms."""
    ham()
    cac_lan_do = []
    for _ in range(so_lan):
        bat_dau = time.perf_counter()
        ham()
        cac_lan_do.append((time.perf_counter() - bat_dau) * 1000)
    return statistics.median(cac_lan_do)


def truy_van_duong_di_ladybug(
    conn: lb.Connection, diem_dau: int, diem_cuoi: int
) -> tuple[int, list[int]]:
    ket_qua = conn.execute(
        """MATCH p = (a:Dinh)-[:LOI_DI* WSHORTEST(met)]-(b:Dinh)
        WHERE a.ma = $diem_dau AND b.ma = $diem_cuoi
        RETURN properties(nodes(p), 'ma') AS lo_trinh,
               list_sum(properties(rels(p), 'met')) AS tong_met""",
        parameters={"diem_dau": str(diem_dau), "diem_cuoi": str(diem_cuoi)},
    )
    dong = next(iter(ket_qua), None)
    if dong is None:
        raise ValueError(
            f"LadybugDB không tìm thấy đường đi {diem_dau} -> {diem_cuoi}."
        )
    lo_trinh, tong_met = dong
    return int(tong_met), [int(ma) for ma in lo_trinh]


def tao_bieu_do(cac_dong: list[dict[str, str]]) -> None:
    """Ghi biểu đồ SVG so sánh thời gian trên trục tung logarit."""
    chieu_rong, chieu_cao = 760, 420
    trai, phai, tren, duoi = 95, 25, 55, 85
    rong_vung = chieu_rong - trai - phai
    cao_vung = chieu_cao - tren - duoi
    gia_tri = [
        float(dong[cot])
        for dong in cac_dong
        for cot in ("python_ms", "ladybug_ms")
    ]
    min_log = math.floor(math.log10(min(gia_tri)))
    max_log = math.ceil(math.log10(max(gia_tri)))
    if min_log == max_log:
        max_log += 1

    def y_tu_ms(milliseconds: float) -> float:
        phan_so = (math.log10(milliseconds) - min_log) / (max_log - min_log)
        return tren + cao_vung * (1 - phan_so)

    buoc_nhom = rong_vung / len(cac_dong)
    rong_cot = min(42, buoc_nhom * 0.28)
    mau = {"python_ms": "#3977b8", "ladybug_ms": "#e38b35"}
    ten = {"python_ms": "Python thuần", "ladybug_ms": "LadybugDB"}
    noi_dung = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{chieu_rong}" '
        f'height="{chieu_cao}" viewBox="0 0 {chieu_rong} {chieu_cao}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="380" y="28" text-anchor="middle" font-family="Arial" '
        'font-size="18" font-weight="bold">Thời gian tìm đường đi ngắn nhất</text>',
    ]
    for mu in range(min_log, max_log + 1):
        y = y_tu_ms(10**mu)
        noi_dung.extend(
            [
                f'<line x1="{trai}" y1="{y:.1f}" x2="{chieu_rong - phai}" '
                f'y2="{y:.1f}" stroke="#dddddd"/>',
                f'<text x="{trai - 10}" y="{y + 4:.1f}" text-anchor="end" '
                f'font-family="Arial" font-size="12">{10**mu} ms</text>',
            ]
        )

    for chi_so, dong in enumerate(cac_dong):
        tam_nhom = trai + buoc_nhom * (chi_so + 0.5)
        for lech, cot in ((-rong_cot / 2, "python_ms"), (rong_cot / 2, "ladybug_ms")):
            milliseconds = float(dong[cot])
            y = y_tu_ms(milliseconds)
            x = tam_nhom + lech - rong_cot / 2
            chieu_cot = rong_cot * 0.9
            noi_dung.extend(
                [
                    f'<rect x="{x:.1f}" y="{y:.1f}" width="{chieu_cot:.1f}" '
                    f'height="{max(1, tren + cao_vung - y):.1f}" fill="{mau[cot]}"/>',
                    f'<text x="{x + chieu_cot / 2:.1f}" y="{y - 6:.1f}" '
                    f'text-anchor="middle" font-family="Arial" font-size="10">'
                    f'{milliseconds:.2f}</text>',
                ]
            )
        noi_dung.append(
            f'<text x="{tam_nhom:.1f}" y="{chieu_cao - 52}" text-anchor="middle" '
            f'font-family="Arial" font-size="13">{int(dong["so_dinh"]):,}</text>'
        )

    noi_dung.extend(
        [
            f'<text x="{chieu_rong / 2}" y="{chieu_cao - 18}" text-anchor="middle" '
            'font-family="Arial" font-size="13">Số đỉnh</text>',
            f'<text x="20" y="{chieu_cao / 2}" text-anchor="middle" '
            'font-family="Arial" font-size="13" transform="rotate(-90 20 '
            f'{chieu_cao / 2})">Thời gian truy vấn (thang log)</text>',
        ]
    )
    for index, cot in enumerate(("python_ms", "ladybug_ms")):
        x = 265 + index * 155
        y = 52
        noi_dung.extend(
            [
                f'<rect x="{x}" y="{y - 11}" width="13" height="13" fill="{mau[cot]}"/>',
                f'<text x="{x + 20}" y="{y}" font-family="Arial" '
                f'font-size="12">{ten[cot]}</text>',
            ]
        )
    noi_dung.append("</svg>")
    DUONG_DAN_BIEU_DO.write_text("\n".join(noi_dung), encoding="utf-8")


def chay_benchmark() -> list[dict[str, str]]:
    cac_dong = []
    for so_dinh in QUY_MO_DO_THI:
        cac_canh = tao_do_thi_tong_hop(so_dinh)
        do_thi_python: dict[int, list[tuple[int, int]]] = defaultdict(list)
        for dau, cuoi, trong_so in cac_canh:
            do_thi_python[dau].append((cuoi, trong_so))
            do_thi_python[cuoi].append((dau, trong_so))

        db, conn = tao_do_thi_ladybug(so_dinh, cac_canh)
        try:
            diem_dau, diem_cuoi = 0, so_dinh - 1
            ket_qua_python = duong_di_ngan_nhat(
                do_thi_python, diem_dau, diem_cuoi
            )
            ket_qua_ladybug = truy_van_duong_di_ladybug(
                conn, diem_dau, diem_cuoi
            )
            if ket_qua_python[0] != ket_qua_ladybug[0]:
                raise RuntimeError(
                    f"Kết quả không khớp với đồ thị {so_dinh} đỉnh: "
                    f"Python={ket_qua_python[0]}, "
                    f"LadybugDB={ket_qua_ladybug[0]}."
                )

            thoi_gian_python = do_thoi_gian_trung_vi(
                lambda: duong_di_ngan_nhat(
                    do_thi_python, diem_dau, diem_cuoi
                ),
                SO_LAN_DO,
            )
            thoi_gian_ladybug = do_thoi_gian_trung_vi(
                lambda: truy_van_duong_di_ladybug(
                    conn, diem_dau, diem_cuoi
                ),
                SO_LAN_DO,
            )
        finally:
            conn.close()
            db.close()

        cac_dong.append(
            {
                "so_dinh": str(so_dinh),
                "so_canh": str(len(cac_canh)),
                "python_ms": f"{thoi_gian_python:.6f}",
                "ladybug_ms": f"{thoi_gian_ladybug:.6f}",
                "do_dai_duong_di_met": str(ket_qua_python[0]),
            }
        )
        print(
            f"{so_dinh:>6} đỉnh | {len(cac_canh):>6} cạnh | "
            f"Python {thoi_gian_python:.3f} ms | "
            f"LadybugDB {thoi_gian_ladybug:.3f} ms | "
            f"cùng khoảng cách {ket_qua_python[0]}"
        )

    with DUONG_DAN_CSV.open("w", newline="", encoding="utf-8-sig") as tep:
        truong = [
            "so_dinh",
            "so_canh",
            "python_ms",
            "ladybug_ms",
            "do_dai_duong_di_met",
        ]
        ghi = csv.DictWriter(tep, fieldnames=truong)
        ghi.writeheader()
        ghi.writerows(cac_dong)
    tao_bieu_do(cac_dong)
    print(f"\nĐã xuất bảng số liệu: {DUONG_DAN_CSV}")
    print(f"Đã xuất biểu đồ SVG: {DUONG_DAN_BIEU_DO}")
    return cac_dong


def main() -> None:
    chay_benchmark()


if __name__ == "__main__":
    main()
