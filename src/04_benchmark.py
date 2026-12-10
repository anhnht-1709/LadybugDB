"""Benchmark thời gian tìm đường đi ngắn nhất giữa LadybugDB và Python thuần."""
from __future__ import annotations

import argparse
import csv
import math
import random
import statistics
import time
from collections import defaultdict
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import ladybug as lb

try:
    from graph_utils import duong_di_ngan_nhat, hien_thi_figure, khoi_tao_matplotlib
except ImportError:
    from src.graph_utils import duong_di_ngan_nhat, hien_thi_figure, khoi_tao_matplotlib


THU_MUC = Path(__file__).resolve().parent
DUONG_DAN_CSV = THU_MUC / "benchmark_results.csv"
DUONG_DAN_BIEU_DO = THU_MUC.parent / "images" / "benchmark_comparison.svg"
DUONG_DAN_BANG_PNG = THU_MUC.parent / "images" / "benchmark_table.png"
QUY_MO_DO_THI = (100, 1_000, 5_000, 10_000)
BAC_TRUNG_BINH = 6
SEED_NGAU_NHIEN = 42
SO_CAP_DO = 20
SO_LAN_DO_OVERHEAD = 20


def tao_do_thi_tong_hop(
    so_dinh: int,
    bac_trung_binh: int = BAC_TRUNG_BINH,
    seed: int = SEED_NGAU_NHIEN,
) -> list[tuple[int, int, int]]:
    """Tạo đồ thị vô hướng liên thông ngẫu nhiên có seed cố định.

    Gồm một đường khung (0-1-...-(n-1)) đảm bảo liên thông và bổ sung các cạnh
    ngẫu nhiên với trọng số trong [10, 100] cho đến khi đạt bậc trung bình
    mong muốn.
    """
    bo_sinh = random.Random(seed)
    tap_canh: dict[tuple[int, int], int] = {
        (dinh, dinh + 1): bo_sinh.randint(10, 100)
        for dinh in range(so_dinh - 1)
    }
    so_canh_muc_tieu = min(
        (so_dinh * bac_trung_binh) // 2,
        (so_dinh * (so_dinh - 1)) // 2,
    )
    while len(tap_canh) < so_canh_muc_tieu:
        u = bo_sinh.randrange(so_dinh)
        v = bo_sinh.randrange(so_dinh)
        if u == v:
            continue
        cap = (u, v) if u < v else (v, u)
        if cap not in tap_canh:
            tap_canh[cap] = bo_sinh.randint(10, 100)
    return [(u, v, trong_so) for (u, v), trong_so in tap_canh.items()]


def sinh_cap_dinh(
    so_dinh: int,
    so_cap: int = SO_CAP_DO,
    seed: int = SEED_NGAU_NHIEN,
) -> list[tuple[int, int]]:
    """Sinh danh sách cặp đỉnh (nguồn, đích) phân biệt, cố định theo seed."""
    bo_sinh = random.Random(seed + so_dinh)
    cac_cap: list[tuple[int, int]] = []
    da_chon: set[tuple[int, int]] = set()
    while len(cac_cap) < so_cap:
        u = bo_sinh.randrange(so_dinh)
        v = bo_sinh.randrange(so_dinh)
        if u == v or (u, v) in da_chon:
            continue
        da_chon.add((u, v))
        cac_cap.append((u, v))
    return cac_cap


def do_chi_phi_co_dinh(conn, so_lan: int = SO_LAN_DO_OVERHEAD) -> float:
    """Đo trung vị chi phí cố định (ms) của bộ máy truy vấn bằng `RETURN 1`."""
    return do_thoi_gian_trung_vi(lambda: next(iter(conn.execute("RETURN 1"))), so_lan)


def tao_do_thi_ladybug(
    so_dinh: int, cac_canh: list[tuple[int, int, int]]
) -> tuple[lb.Database, lb.Connection]:
    """Tạo đồ thị benchmark trong DB bộ nhớ; thời gian nạp không tính vào đo."""
    import ladybug as lb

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
    chieu_rong, chieu_cao = 760, 445
    trai, phai, tren, duoi = 95, 25, 82, 85
    rong_vung = chieu_rong - trai - phai
    cao_vung = chieu_cao - tren - duoi
    gia_tri = [
        float(dong[cot])
        for dong in cac_dong
        for cot in ("python_ms", "ladybug_ms")
    ]
    min_log = math.floor(math.log10(min(gia_tri)))
    max_log = math.ceil(math.log10(max(gia_tri) * 1.4))
    if min_log == max_log:
        max_log += 1

    def y_tu_ms(milliseconds: float) -> float:
        phan_so = (math.log10(milliseconds) - min_log) / (max_log - min_log)
        return tren + cao_vung * (1 - phan_so)

    buoc_nhom = rong_vung / len(cac_dong)
    rong_cot = min(44, buoc_nhom * 0.28)
    mau = {"python_ms": "#3977b8", "ladybug_ms": "#e38b35"}
    ten = {"python_ms": "Python thuần (heapq)", "ladybug_ms": "LadybugDB (WSHORTEST)"}
    noi_dung = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{chieu_rong}" '
        f'height="{chieu_cao}" viewBox="0 0 {chieu_rong} {chieu_cao}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="380" y="28" text-anchor="middle" font-family="Arial" '
        'font-size="18" font-weight="bold" fill="#172b4d">'
        'Thời gian tìm đường đi ngắn nhất theo quy mô đồ thị</text>',
    ]
    for index, cot in enumerate(("python_ms", "ladybug_ms")):
        x = 205 + index * 195
        y = 56
        noi_dung.extend(
            [
                f'<rect x="{x}" y="{y - 11}" width="13" height="13" rx="2" fill="{mau[cot]}"/>',
                f'<text x="{x + 20}" y="{y}" font-family="Arial" '
                f'font-size="12" fill="#333333">{ten[cot]}</text>',
            ]
        )

    for mu in range(min_log, max_log + 1):
        y = y_tu_ms(10**mu)
        nhan_truc = f"{10**mu:g} ms"
        noi_dung.extend(
            [
                f'<line x1="{trai}" y1="{y:.1f}" x2="{chieu_rong - phai}" '
                f'y2="{y:.1f}" stroke="#e2e8f0"/>',
                f'<text x="{trai - 10}" y="{y + 4:.1f}" text-anchor="end" '
                f'font-family="Arial" font-size="12" fill="#475569">{nhan_truc}</text>',
            ]
        )
    noi_dung.append(
        f'<line x1="{trai}" y1="{tren + cao_vung:.1f}" '
        f'x2="{chieu_rong - phai}" y2="{tren + cao_vung:.1f}" stroke="#94a3b8"/>'
    )

    for chi_so, dong in enumerate(cac_dong):
        tam_nhom = trai + buoc_nhom * (chi_so + 0.5)
        for lech, cot in ((-rong_cot / 2, "python_ms"), (rong_cot / 2, "ladybug_ms")):
            milliseconds = float(dong[cot])
            y = y_tu_ms(milliseconds)
            x = tam_nhom + lech - rong_cot / 2
            chieu_cot = rong_cot * 0.9
            nhan_gia_tri = (
                f"{milliseconds:.3f}" if milliseconds < 0.1 else f"{milliseconds:.2f}"
            )
            noi_dung.extend(
                [
                    f'<rect x="{x:.1f}" y="{y:.1f}" width="{chieu_cot:.1f}" '
                    f'height="{max(1, tren + cao_vung - y):.1f}" fill="{mau[cot]}"/>',
                    f'<text x="{x + chieu_cot / 2:.1f}" y="{y - 6:.1f}" '
                    f'text-anchor="middle" font-family="Arial" font-size="10.5" '
                    f'fill="#1e293b">{nhan_gia_tri}</text>',
                ]
            )
        so_dinh_hien_thi = f'{int(dong["so_dinh"]):,}'.replace(",", ".")
        noi_dung.append(
            f'<text x="{tam_nhom:.1f}" y="{chieu_cao - 52}" text-anchor="middle" '
            f'font-family="Arial" font-size="13" fill="#1e293b">{so_dinh_hien_thi}</text>'
        )

    noi_dung.extend(
        [
            f'<text x="{chieu_rong / 2}" y="{chieu_cao - 18}" text-anchor="middle" '
            f'font-family="Arial" font-size="12.5" fill="#334155">'
            f'Số đỉnh (bậc TB = {BAC_TRUNG_BINH}, trung vị trên {SO_CAP_DO} cặp đỉnh ngẫu nhiên)</text>',
            f'<text x="22" y="{tren + cao_vung / 2:.1f}" text-anchor="middle" '
            f'font-family="Arial" font-size="13" fill="#334155" '
            f'transform="rotate(-90 22 {tren + cao_vung / 2:.1f})">'
            'Thời gian truy vấn (ms, thang log)</text>',
        ]
    )
    noi_dung.append("</svg>")
    DUONG_DAN_BIEU_DO.write_text("\n".join(noi_dung), encoding="utf-8")


def _tai_font(co_chu: int, in_dam: bool = False):
    """Tải font hỗ trợ tiếng Việt có sẵn trên hệ điều hành."""
    from PIL import ImageFont

    ung_vien = (
        [
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/System/Library/Fonts/Supplemental/Tahoma Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
        ]
        if in_dam
        else [
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/System/Library/Fonts/Supplemental/Tahoma.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "C:/Windows/Fonts/arial.ttf",
        ]
    )
    for duong_dan in ung_vien:
        if Path(duong_dan).exists():
            return ImageFont.truetype(duong_dan, co_chu)
    return ImageFont.load_default()


def tao_anh_bang(cac_dong: list[dict[str, str]]) -> bool:
    """Xuất ảnh PNG bảng kết quả benchmark từ đúng dữ liệu vừa đo."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return False

    chieu_rong, chieu_cao = 1280, 470
    anh = Image.new("RGBA", (chieu_rong, chieu_cao), "white")
    ve = ImageDraw.Draw(anh)

    font_tieu_de = _tai_font(34, in_dam=True)
    font_phu_de = _tai_font(19, in_dam=False)
    font_header = _tai_font(20, in_dam=True)
    font_o = _tai_font(20, in_dam=False)

    overhead_hien_thi = (
        f"; overhead RETURN 1 ≈ {float(cac_dong[0]['overhead_ms']):.3f} ms"
        if cac_dong and "overhead_ms" in cac_dong[0]
        else ""
    )
    tieu_de = "BẢNG KẾT QUẢ BENCHMARK ĐƯỜNG ĐI NGẮN NHẤT"
    phu_de = (
        f"Đồ thị liên thông ngẫu nhiên (bậc TB = {BAC_TRUNG_BINH}, seed = {SEED_NGAU_NHIEN}); "
        f"trung vị trên {SO_CAP_DO} cặp đỉnh{overhead_hien_thi}"
    )
    ve.text((chieu_rong / 2, 46), tieu_de, fill="#16293d", font=font_tieu_de, anchor="mm")
    ve.text((chieu_rong / 2, 95), phu_de, fill="#334155", font=font_phu_de, anchor="mm")

    le_trai = 50
    y_dau = 142
    cao_header = 64
    cao_dong = 56
    do_rong_cot = [180, 180, 260, 240, 320]
    ten_cot = [
        "Số đỉnh",
        "Số cạnh",
        "Python thuần (ms)",
        "LadybugDB (ms)",
        "Tỷ lệ (Ladybug / Python)",
    ]

    x = le_trai
    for tieu_de_cot, rong in zip(ten_cot, do_rong_cot):
        ve.rectangle(
            [x, y_dau, x + rong, y_dau + cao_header],
            fill="#1f497d",
            outline="#d0d7de",
            width=1,
        )
        ve.text(
            (x + rong / 2, y_dau + cao_header / 2),
            tieu_de_cot,
            fill="white",
            font=font_header,
            anchor="mm",
        )
        x += rong

    for chi_so, dong in enumerate(cac_dong):
        y = y_dau + cao_header + chi_so * cao_dong
        mau_nen = "#ffffff" if chi_so % 2 == 0 else "#f3f6fa"
        cac_gia_tri = [
            f'{int(dong["so_dinh"]):,}'.replace(",", "."),
            f'{int(dong["so_canh"]):,}'.replace(",", "."),
            f'{float(dong["python_ms"]):.3f}',
            f'{float(dong["ladybug_ms"]):.3f}',
            f'{float(dong["ty_le_cham_hon"]):.2f}x',
        ]
        x = le_trai
        for gia_tri, rong in zip(cac_gia_tri, do_rong_cot):
            ve.rectangle(
                [x, y, x + rong, y + cao_dong],
                fill=mau_nen,
                outline="#d0d7de",
                width=1,
            )
            ve.text(
                (x + rong / 2, y + cao_dong / 2),
                gia_tri,
                fill="#1e293b",
                font=font_o,
                anchor="mm",
            )
            x += rong

    anh.save(DUONG_DAN_BANG_PNG)
    return True


def chay_benchmark(luu_tep: bool = False) -> list[dict[str, str]]:
    cac_dong = []
    overhead_ms: float | None = None

    for so_dinh in QUY_MO_DO_THI:
        cac_canh = tao_do_thi_tong_hop(so_dinh)
        do_thi_python: dict[int, list[tuple[int, int]]] = defaultdict(list)
        for dau, cuoi, trong_so in cac_canh:
            do_thi_python[dau].append((cuoi, trong_so))
            do_thi_python[cuoi].append((dau, trong_so))

        cac_cap = sinh_cap_dinh(so_dinh, SO_CAP_DO, SEED_NGAU_NHIEN)
        db, conn = tao_do_thi_ladybug(so_dinh, cac_canh)
        try:
            if overhead_ms is None:
                overhead_ms = do_chi_phi_co_dinh(conn)
                print(
                    f"Chi phí cố định bộ máy truy vấn LadybugDB (`RETURN 1`, "
                    f"trung vị {SO_LAN_DO_OVERHEAD} lần): {overhead_ms:.3f} ms\n"
                )

            # Làm nóng trên cặp đầu tiên trước khi đo chính thức
            u_warm, v_warm = cac_cap[0]
            duong_di_ngan_nhat(do_thi_python, u_warm, v_warm)
            truy_van_duong_di_ladybug(conn, u_warm, v_warm)

            thoi_gian_cac_cap_py: list[float] = []
            thoi_gian_cac_cap_lb: list[float] = []
            for diem_dau, diem_cuoi in cac_cap:
                bat_dau = time.perf_counter()
                ket_qua_python = duong_di_ngan_nhat(
                    do_thi_python, diem_dau, diem_cuoi
                )
                thoi_gian_cac_cap_py.append((time.perf_counter() - bat_dau) * 1000)

                bat_dau = time.perf_counter()
                ket_qua_ladybug = truy_van_duong_di_ladybug(
                    conn, diem_dau, diem_cuoi
                )
                thoi_gian_cac_cap_lb.append((time.perf_counter() - bat_dau) * 1000)

                if ket_qua_python[0] != ket_qua_ladybug[0]:
                    raise RuntimeError(
                        f"Kết quả không khớp với đồ thị {so_dinh} đỉnh "
                        f"({diem_dau} -> {diem_cuoi}): "
                        f"Python={ket_qua_python[0]}, "
                        f"LadybugDB={ket_qua_ladybug[0]}."
                    )

            thoi_gian_python = statistics.median(thoi_gian_cac_cap_py)
            thoi_gian_ladybug = statistics.median(thoi_gian_cac_cap_lb)
        finally:
            conn.close()
            db.close()

        ty_le = thoi_gian_ladybug / thoi_gian_python
        cac_dong.append(
            {
                "so_dinh": str(so_dinh),
                "so_canh": str(len(cac_canh)),
                "so_cap": str(len(cac_cap)),
                "python_ms": f"{thoi_gian_python:.6f}",
                "ladybug_ms": f"{thoi_gian_ladybug:.6f}",
                "ty_le_cham_hon": f"{ty_le:.4f}",
                "overhead_ms": f"{overhead_ms:.6f}",
            }
        )
        print(
            f"{so_dinh:>6} đỉnh | {len(cac_canh):>6} cạnh | "
            f"Python {thoi_gian_python:.3f} ms | "
            f"LadybugDB {thoi_gian_ladybug:.3f} ms | "
            f"tỷ lệ {ty_le:.2f}x (khớp {len(cac_cap)}/{len(cac_cap)} cặp)"
        )

    if luu_tep:
        with DUONG_DAN_CSV.open("w", newline="", encoding="utf-8-sig") as tep:
            truong = [
                "so_dinh",
                "so_canh",
                "so_cap",
                "python_ms",
                "ladybug_ms",
                "ty_le_cham_hon",
                "overhead_ms",
            ]
            ghi = csv.DictWriter(tep, fieldnames=truong)
            ghi.writeheader()
            ghi.writerows(cac_dong)
        tao_bieu_do(cac_dong)
        print(f"\nĐã xuất bảng số liệu: {DUONG_DAN_CSV}")
        print(f"Đã xuất biểu đồ SVG: {DUONG_DAN_BIEU_DO}")
        if tao_anh_bang(cac_dong):
            print(f"Đã xuất ảnh bảng PNG: {DUONG_DAN_BANG_PNG}")
    return cac_dong


def hien_thi_bieu_do_benchmark(cac_dong: list[dict[str, str]]) -> None:
    """Vẽ trực tiếp biểu đồ thang logarit và bảng số liệu benchmark bằng Matplotlib."""
    import numpy as np

    plt = khoi_tao_matplotlib()

    nhan = [f"{int(d['so_dinh']):,}".replace(",", ".") for d in cac_dong]
    py_ms = [float(d["python_ms"]) for d in cac_dong]
    lb_ms = [float(d["ladybug_ms"]) for d in cac_dong]
    overhead = float(cac_dong[0]["overhead_ms"])

    x = np.arange(len(nhan))
    w = 0.34

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16.0, 6.4), facecolor="#f8fafc")
    ax1.set_facecolor("#ffffff")
    ax2.set_facecolor("#f8fafc")

    bars_py = ax1.bar(x - w / 2, py_ms, width=w, color="#2563eb", label="Python thuần (heapq)")
    bars_lb = ax1.bar(x + w / 2, lb_ms, width=w, color="#ea580c", label="LadybugDB (WSHORTEST)")
    ax1.set_yscale("log")
    ax1.set_ylim(0.01, max(lb_ms) * 4.5)
    ax1.set_xticks(x)
    ax1.set_xticklabels(nhan, fontsize=10)
    ax1.set_xlabel("Số đỉnh (bậc TB = 6, trung vị 20 cặp ngẫu nhiên)", fontsize=9.8, color="#334155")
    ax1.set_ylabel("Thời gian truy vấn (ms, thang log)", fontsize=9.8, color="#334155")
    ax1.set_title("Biểu đồ so sánh thời gian tìm đường đi ngắn nhất", fontsize=12, fontweight="bold", color="#0f172a", pad=10)
    ax1.grid(axis="y", which="major", linestyle=":", alpha=0.55)
    ax1.legend(loc="upper left", fontsize=9.2)
    for spine in ("top", "right"):
        ax1.spines[spine].set_visible(False)

    for b, val in zip(bars_py, py_ms):
        ax1.text(b.get_x() + b.get_width() / 2, val * 1.15, f"{val:.3f}" if val < 0.1 else f"{val:.2f}", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color="#1e3a8a")
    for b, val in zip(bars_lb, lb_ms):
        ax1.text(b.get_x() + b.get_width() / 2, val * 1.15, f"{val:.2f}", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color="#9a3412")

    ax2.axis("off")
    ax2.set_title("Bảng số liệu đo trực tiếp trên máy hiện tại", fontsize=12, fontweight="bold", color="#0f172a", pad=10)
    du_lieu_bang = [
        [
            f"{int(d['so_dinh']):,}".replace(",", "."),
            f"{int(d['so_canh']):,}".replace(",", "."),
            f"{float(d['python_ms']):.3f}",
            f"{float(d['ladybug_ms']):.3f}",
            f"{float(d['ty_le_cham_hon']):.2f}x",
        ]
        for d in cac_dong
    ]
    tbl = ax2.table(
        cellText=du_lieu_bang,
        colLabels=["Số đỉnh", "Số cạnh", "Python (ms)", "LadybugDB (ms)", "Tỷ lệ"],
        loc="center",
        bbox=[0.02, 0.28, 0.96, 0.56],
        cellLoc="center",
    )
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(9.8)
    for (r, _), cell in tbl.get_celld().items():
        cell.set_edgecolor("#cbd5e1")
        if r == 0:
            cell.set_facecolor("#dbeafe")
            cell.set_text_props(weight="bold", color="#1e3a8a")
        else:
            cell.set_facecolor("#ffffff" if r % 2 == 1 else "#f1f5f9")

    ax2.text(
        0.5,
        0.14,
        f"Chi phí cố định bộ máy truy vấn (`RETURN 1`, trung vị {SO_LAN_DO_OVERHEAD} lần): {overhead:.3f} ms\n"
        f"Đối chiếu chéo: khớp 100% ({SO_CAP_DO}/{SO_CAP_DO} cặp) ở cả 4 quy mô đồ thị.",
        ha="center",
        va="center",
        fontsize=9.3,
        color="#334155",
        transform=ax2.transAxes,
        bbox={"boxstyle": "round,pad=0.45", "fc": "#ffffff", "ec": "#cbd5e1"},
    )

    fig.suptitle(
        "Kết quả Benchmark hiệu năng: Python thuần (Dijkstra heapq) vs LadybugDB (WSHORTEST)",
        fontsize=14,
        fontweight="bold",
        color="#0f172a",
        y=0.98,
    )
    fig.tight_layout(rect=(0.01, 0.03, 0.99, 0.93))
    hien_thi_figure(fig)


def main() -> None:
    bo_doc = argparse.ArgumentParser(
        description="Benchmark thời gian tìm đường đi ngắn nhất giữa LadybugDB và Python thuần."
    )
    bo_doc.add_argument(
        "--save",
        action="store_true",
        help="lưu thêm tệp CSV, SVG và PNG vào thư mục dự án (mặc định chỉ hiển thị đáp án)",
    )
    bo_doc.add_argument(
        "--no-show",
        action="store_true",
        help="không mở cửa sổ biểu đồ kết quả sau khi chạy",
    )
    tuy_chon = bo_doc.parse_args()

    cac_dong = chay_benchmark(luu_tep=tuy_chon.save)
    hien_thi_bieu_do_benchmark(cac_dong)


if __name__ == "__main__":
    main()
