"""Các hàm thuật toán đồ thị (BFS, Dijkstra) và vẽ sơ đồ NetworkX dùng chung."""
from __future__ import annotations

import heapq
import math
import sys
from collections import deque
from typing import Hashable, TypeVar

DinhT = TypeVar("DinhT", bound=Hashable)

# Tọa độ đặt sẵn cho 8 tòa nhà để sơ đồ thoáng, ít giao cắt cạnh
VI_TRI_DINH: dict[str, tuple[float, float]] = {
    "KTX": (0.8, 4.1),
    "A": (2.7, 6.2),
    "C": (6.3, 6.2),
    "TV": (4.7, 4.15),
    "CT": (2.9, 2.3),
    "TD": (2.5, 0.35),
    "B": (6.5, 2.15),
    "TN": (8.35, 4.05),
}

# Độ lệch nhãn tên tòa nhà (dx, dy) tính từ tâm nút để tránh đè vòng tròn nút và cạnh
DO_LECH_TEN: dict[str, tuple[float, float]] = {
    "KTX": (-0.25, -0.92),
    "A": (0.0, 0.90),
    "C": (0.0, 0.90),
    "TV": (0.0, -0.90),
    "CT": (0.0, -0.90),
    "TD": (0.0, -0.90),
    "B": (0.0, -0.90),
    "TN": (0.28, -0.92),
}


def khoi_tao_matplotlib():
    """Nạp matplotlib (dùng backend Agg khi có --no-show) và cấu hình font tiếng Việt."""
    import matplotlib

    if "--no-show" in sys.argv:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams["font.sans-serif"] = ["Arial", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    return plt


def hien_thi_figure(fig) -> None:
    """Hiển thị trực tiếp cửa sổ đồ thị Matplotlib (không lưu ảnh; bỏ qua nếu --no-show)."""
    plt = khoi_tao_matplotlib()
    if "--no-show" in sys.argv:
        plt.close(fig)
    else:
        plt.show()


def doc_do_thi_campus_nx(conn):
    """Đọc toàn bộ bảng đỉnh ToaNha và bảng quan hệ LOI_DI từ LadybugDB vào NetworkX."""
    import networkx as nx

    do_thi = nx.Graph()
    for ma, ten in conn.execute("MATCH (t:ToaNha) RETURN t.ma, t.ten ORDER BY t.ma"):
        do_thi.add_node(ma, ten=ten)

    for dau, cuoi, met in conn.execute(
        "MATCH (a:ToaNha)-[r:LOI_DI]->(b:ToaNha) RETURN a.ma, b.ma, r.met"
    ):
        do_thi.add_edge(dau, cuoi, met=int(met))

    return do_thi


def lay_vi_tri_dinh(do_thi) -> dict[str, tuple[float, float]]:
    """Dùng tọa độ đặt sẵn cho các tòa nhà đã biết; fallback spring_layout nếu có đỉnh mới."""
    import networkx as nx

    if all(n in VI_TRI_DINH for n in do_thi.nodes):
        return {n: VI_TRI_DINH[n] for n in do_thi.nodes}
    return nx.spring_layout(do_thi, seed=42)


def _ve_ten_toa_nha(ax, do_thi, pos: dict[str, tuple[float, float]], phu_de: dict[str, str] | None = None) -> None:
    """Ghi tên tiếng Việt (và phụ đề nếu có) của từng tòa nhà phía trên/dưới nút."""
    for ma, (x, y) in pos.items():
        dx, dy = DO_LECH_TEN.get(ma, (0.0, -0.90))
        ten = do_thi.nodes[ma].get("ten", "")
        if ten == "Giảng đường trung tâm":
            ten = "Giảng đường"
        elif ten == "Khu thí nghiệm":
            ten = "Thí nghiệm"
        if phu_de and ma in phu_de:
            ten = f"{ten} {phu_de[ma]}"
        ax.text(
            x + dx,
            y + dy,
            ten,
            fontsize=7.6,
            color="#334155",
            ha="center",
            va="center",
        )


def _ve_nhan_trong_so(
    ax,
    do_thi,
    pos: dict[str, tuple[float, float]],
    mau_canh_noi_bat: dict[frozenset[str], str],
    canh_bi_dong: frozenset[str] | None = None,
) -> None:
    """Vẽ nhãn trọng số (mét) nằm trên cùng để không bị mũi tên tuyến đường đè lên."""
    vi_tri_rieng = {
        frozenset(("TV", "TN")): ("TV", 0.34),
        frozenset(("C", "B")): ("B", 0.32),
        frozenset(("B", "TN")): ("B", 0.42),
    }

    for u, v, data in do_thi.edges(data=True):
        khoa = frozenset((u, v))
        ti_le = 0.5
        if khoa in vi_tri_rieng:
            dinh_gan, t = vi_tri_rieng[khoa]
            ti_le = t if u == dinh_gan else 1.0 - t
        elif canh_bi_dong is not None and khoa == canh_bi_dong and "CT" in khoa:
            ti_le = 0.42 if u == "CT" else 0.58

        x1, y1 = pos[u]
        x2, y2 = pos[v]
        lx = x1 + (x2 - x1) * ti_le
        ly = y1 + (y2 - y1) * ti_le

        if canh_bi_dong is not None and khoa == canh_bi_dong:
            ax.text(
                lx,
                ly,
                f"Đóng ({data['met']} m)",
                fontsize=7.2,
                fontweight="bold",
                color="#dc2626",
                ha="center",
                va="center",
                bbox={"boxstyle": "round,pad=0.22", "fc": "#fef2f2", "ec": "#dc2626", "lw": 1.2},
                zorder=7,
            )
            continue

        mau = mau_canh_noi_bat.get(khoa)
        if mau:
            ax.text(
                lx,
                ly,
                f"{data['met']} m",
                fontsize=7.6,
                fontweight="bold",
                color=mau,
                ha="center",
                va="center",
                bbox={"boxstyle": "round,pad=0.20", "fc": "#ffffff", "ec": mau, "lw": 1.3},
                zorder=6,
            )
        else:
            ax.text(
                lx,
                ly,
                f"{data['met']} m",
                fontsize=7.2,
                color="#64748b",
                ha="center",
                va="center",
                bbox={"boxstyle": "round,pad=0.16", "fc": "#f8fafc", "ec": "none", "alpha": 0.92},
                zorder=5,
            )


def ve_panel_campus(
    ax,
    do_thi,
    tieu_de: str,
    bac_dinh: dict[str, int] | None = None,
    chu_thich_duoi: str | None = None,
) -> None:
    """Vẽ sơ đồ Campus Graph (có thể tô màu theo bậc & vai trò đỉnh từ Cypher)."""
    import matplotlib.patches as mpatches
    import networkx as nx

    pos = lay_vi_tri_dinh(do_thi)
    ax.set_facecolor("#f8fafc")

    nx.draw_networkx_edges(do_thi, pos, ax=ax, edge_color="#94a3b8", width=1.8)
    _ve_nhan_trong_so(ax, do_thi, pos, {})

    node_colors, edge_colors, label_colors, node_sizes = [], [], {}, []
    phu_de: dict[str, str] = {}
    if bac_dinh:
        bac_max = max(bac_dinh.values())
        bac_min = min(bac_dinh.values())
        for n in do_thi.nodes:
            b = bac_dinh[n]
            phu_de[n] = f"(bậc {b})"
            if b == bac_max:
                node_colors.append("#1d4ed8")
                edge_colors.append("#1e3a8a")
                label_colors[n] = "#ffffff"
                node_sizes.append(720)
            elif b == bac_min:
                node_colors.append("#fef3c7")
                edge_colors.append("#d97706")
                label_colors[n] = "#78350f"
                node_sizes.append(560)
            else:
                node_colors.append("#dbeafe")
                edge_colors.append("#2563eb")
                label_colors[n] = "#1e293b"
                node_sizes.append(640)
    else:
        for n in do_thi.nodes:
            node_colors.append("#ffffff")
            edge_colors.append("#2563eb")
            label_colors[n] = "#0f172a"
            node_sizes.append(650)

    nx.draw_networkx_nodes(
        do_thi,
        pos,
        ax=ax,
        node_size=node_sizes,
        node_color=node_colors,
        edgecolors=edge_colors,
        linewidths=2.0,
    )
    for n, color in label_colors.items():
        nx.draw_networkx_labels(
            do_thi, pos, labels={n: n}, ax=ax, font_size=8.5, font_weight="bold", font_color=color
        )
    _ve_ten_toa_nha(ax, do_thi, pos, phu_de if bac_dinh else None)

    tieu_de_day_du = f"{tieu_de}\n{chu_thich_duoi}" if chu_thich_duoi else tieu_de
    ax.set_title(tieu_de_day_du, fontsize=10.5, fontweight="bold", color="#0f172a", pad=8, linespacing=1.3)
    if bac_dinh:
        handles = [
            mpatches.Patch(facecolor="#1d4ed8", edgecolor="#1e3a8a", label="Trung tâm (bậc 4: B, C, TV)"),
            mpatches.Patch(facecolor="#dbeafe", edgecolor="#2563eb", label="Trung gian (bậc 3: A, CT, KTX, TN)"),
            mpatches.Patch(facecolor="#fef3c7", edgecolor="#d97706", label="Biên (bậc 2: TD)"),
        ]
        ax.legend(
            handles=handles,
            loc="upper center",
            bbox_to_anchor=(0.5, 0.02),
            ncol=2,
            frameon=True,
            facecolor="#ffffff",
            edgecolor="#cbd5e1",
            fontsize=7.5,
            columnspacing=1.0,
        )
    ax.set_xlim(-0.7, 9.8)
    ax.set_ylim(-0.9, 7.6)
    ax.axis("off")


def ve_panel_tuyen_duong(
    ax,
    do_thi,
    tuyen: list[str],
    mau_chinh: str,
    mau_nen_giua: str,
    tieu_de: str,
    nhan_chu_thich: str,
) -> None:
    """Vẽ một tuyến đường đơn trả về từ LadybugDB."""
    import matplotlib.lines as mlines
    import networkx as nx

    pos = lay_vi_tri_dinh(do_thi)
    ax.set_facecolor("#f8fafc")

    canh_tuyen = list(zip(tuyen, tuyen[1:]))
    tap_canh = {frozenset(e) for e in canh_tuyen}
    canh_nen = [e for e in do_thi.edges if frozenset(e) not in tap_canh]
    nx.draw_networkx_edges(do_thi, pos, edgelist=canh_nen, ax=ax, edge_color="#cbd5e1", width=1.6)

    g_huong = nx.DiGraph()
    g_huong.add_nodes_from(do_thi.nodes)
    nx.draw_networkx_edges(
        g_huong,
        pos,
        edgelist=canh_tuyen,
        ax=ax,
        edge_color=mau_chinh,
        width=2.8,
        arrows=True,
        arrowstyle="-|>",
        arrowsize=15,
        min_source_margin=15,
        min_target_margin=15,
    )
    _ve_nhan_trong_so(ax, do_thi, pos, {k: mau_chinh for k in tap_canh})

    dau_cuoi = {tuyen[0], tuyen[-1]}
    giua = set(tuyen) - dau_cuoi
    node_colors, edge_colors, label_colors = [], [], {}
    for n in do_thi.nodes:
        if n in dau_cuoi:
            node_colors.append(mau_chinh)
            edge_colors.append(mau_chinh)
            label_colors[n] = "#ffffff"
        elif n in giua:
            node_colors.append(mau_nen_giua)
            edge_colors.append(mau_chinh)
            label_colors[n] = "#1e293b"
        else:
            node_colors.append("#ffffff")
            edge_colors.append("#94a3b8")
            label_colors[n] = "#334155"

    nx.draw_networkx_nodes(
        do_thi,
        pos,
        ax=ax,
        node_size=650,
        node_color=node_colors,
        edgecolors=edge_colors,
        linewidths=2.0,
    )
    for n, color in label_colors.items():
        nx.draw_networkx_labels(
            do_thi, pos, labels={n: n}, ax=ax, font_size=8.5, font_weight="bold", font_color=color
        )
    _ve_ten_toa_nha(ax, do_thi, pos)

    ax.set_title(tieu_de, fontsize=10.8, fontweight="bold", color="#0f172a", pad=8)
    handle = mlines.Line2D([], [], color=mau_chinh, linewidth=2.8, label=nhan_chu_thich)
    ax.legend(
        handles=[handle],
        loc="upper center",
        bbox_to_anchor=(0.5, 0.02),
        frameon=True,
        facecolor="#ffffff",
        edgecolor="#cbd5e1",
        fontsize=7.8,
    )
    ax.set_xlim(-0.7, 9.8)
    ax.set_ylim(-0.9, 7.6)
    ax.axis("off")


def ve_panel_so_sanh_hai_tuyen(
    ax,
    do_thi,
    kq_shortest: dict,
    kq_wshortest: dict,
    diem_dau: str,
    diem_cuoi: str,
) -> None:
    """Vẽ sơ đồ so sánh SHORTEST (cam) và WSHORTEST (xanh dương) trên cùng đồ thị."""
    import matplotlib.lines as mlines
    import networkx as nx

    pos = lay_vi_tri_dinh(do_thi)
    ax.set_facecolor("#f8fafc")

    tuyen_s = kq_shortest["lo_trinh"]
    tuyen_w = kq_wshortest["lo_trinh"]
    canh_s = list(zip(tuyen_s, tuyen_s[1:]))
    canh_w = list(zip(tuyen_w, tuyen_w[1:]))
    tap_canh_s = {frozenset(e) for e in canh_s}
    tap_canh_w = {frozenset(e) for e in canh_w}
    canh_chung = tap_canh_s & tap_canh_w

    canh_nen = [e for e in do_thi.edges if frozenset(e) not in (tap_canh_s | tap_canh_w)]
    nx.draw_networkx_edges(do_thi, pos, edgelist=canh_nen, ax=ax, edge_color="#cbd5e1", width=1.6)

    g_huong = nx.DiGraph()
    g_huong.add_nodes_from(do_thi.nodes)
    for u, v in canh_s:
        rad = 0.14 if frozenset((u, v)) in canh_chung else 0.0
        nx.draw_networkx_edges(
            g_huong,
            pos,
            edgelist=[(u, v)],
            ax=ax,
            edge_color="#ea580c",
            width=2.8,
            arrows=True,
            arrowstyle="-|>",
            arrowsize=15,
            min_source_margin=15,
            min_target_margin=15,
            connectionstyle=f"arc3,rad={rad}",
        )
    for u, v in canh_w:
        rad = -0.14 if frozenset((u, v)) in canh_chung else 0.0
        nx.draw_networkx_edges(
            g_huong,
            pos,
            edgelist=[(u, v)],
            ax=ax,
            edge_color="#1d4ed8",
            width=2.8,
            arrows=True,
            arrowstyle="-|>",
            arrowsize=15,
            min_source_margin=15,
            min_target_margin=15,
            connectionstyle=f"arc3,rad={rad}",
        )

    mau_canh: dict[frozenset[str], str] = {}
    for k in tap_canh_s:
        mau_canh[k] = "#ea580c"
    for k in tap_canh_w:
        mau_canh[k] = "#7c3aed" if k in canh_chung else "#1d4ed8"
    _ve_nhan_trong_so(ax, do_thi, pos, mau_canh)

    dau_cuoi = {diem_dau, diem_cuoi}
    giua_s = set(tuyen_s) - dau_cuoi
    giua_w = set(tuyen_w) - dau_cuoi
    giua_chung = giua_s & giua_w

    node_colors, edge_colors, label_colors = [], [], {}
    for n in do_thi.nodes:
        if n in dau_cuoi:
            node_colors.append("#1e293b")
            edge_colors.append("#1e293b")
            label_colors[n] = "#ffffff"
        elif n in giua_chung:
            node_colors.append("#ede9fe")
            edge_colors.append("#7c3aed")
            label_colors[n] = "#1e293b"
        elif n in giua_s:
            node_colors.append("#ffedd5")
            edge_colors.append("#ea580c")
            label_colors[n] = "#1e293b"
        elif n in giua_w:
            node_colors.append("#dbeafe")
            edge_colors.append("#1d4ed8")
            label_colors[n] = "#1e293b"
        else:
            node_colors.append("#ffffff")
            edge_colors.append("#94a3b8")
            label_colors[n] = "#334155"

    nx.draw_networkx_nodes(
        do_thi,
        pos,
        ax=ax,
        node_size=650,
        node_color=node_colors,
        edgecolors=edge_colors,
        linewidths=2.0,
    )
    for n, color in label_colors.items():
        nx.draw_networkx_labels(
            do_thi, pos, labels={n: n}, ax=ax, font_size=8.5, font_weight="bold", font_color=color
        )
    _ve_ten_toa_nha(ax, do_thi, pos)

    chuoi_s = " → ".join(tuyen_s)
    chuoi_w = " → ".join(tuyen_w)
    ax.set_title(
        f"So sánh SHORTEST và WSHORTEST ({diem_dau} → {diem_cuoi})",
        fontsize=10.8,
        fontweight="bold",
        color="#0f172a",
        pad=8,
    )
    handles = [
        mlines.Line2D(
            [], [], color="#ea580c", linewidth=2.8,
            label=f"SHORTEST (BFS): {chuoi_s} ({kq_shortest['so_canh']} cạnh · {kq_shortest['tong_met']} m)",
        ),
        mlines.Line2D(
            [], [], color="#1d4ed8", linewidth=2.8,
            label=f"WSHORTEST (Dijkstra): {chuoi_w} ({kq_wshortest['so_canh']} cạnh · {kq_wshortest['tong_met']} m)",
        ),
    ]
    ax.legend(
        handles=handles,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.02),
        frameon=True,
        facecolor="#ffffff",
        edgecolor="#cbd5e1",
        fontsize=7.7,
    )
    ax.set_xlim(-0.7, 9.8)
    ax.set_ylim(-0.9, 7.6)
    ax.axis("off")


def ve_panel_dong_loi_di(
    ax,
    do_thi,
    loi_di_dong: tuple[str, str],
    lo_trinh_goc: list[str],
    tong_goc: int,
    lo_trinh_moi: list[str] | None,
    tong_moi: int | None,
) -> None:
    """Vẽ sơ đồ mô phỏng đóng một lối đi bằng bộ lọc đệ quy Cypher WSHORTEST."""
    import matplotlib.lines as mlines
    import networkx as nx

    pos = lay_vi_tri_dinh(do_thi)
    ax.set_facecolor("#f8fafc")

    khoa_dong = frozenset(loi_di_dong)
    canh_goc = list(zip(lo_trinh_goc, lo_trinh_goc[1:]))
    canh_moi = list(zip(lo_trinh_moi, lo_trinh_moi[1:])) if lo_trinh_moi else []
    tap_goc = {frozenset(e) for e in canh_goc}
    tap_moi = {frozenset(e) for e in canh_moi}

    canh_nen = [e for e in do_thi.edges if frozenset(e) not in (tap_goc | tap_moi | {khoa_dong})]
    nx.draw_networkx_edges(do_thi, pos, edgelist=canh_nen, ax=ax, edge_color="#cbd5e1", width=1.6)

    nx.draw_networkx_edges(
        do_thi, pos, edgelist=[loi_di_dong], ax=ax, edge_color="#dc2626", width=2.4, style="dashed"
    )

    g_huong = nx.DiGraph()
    g_huong.add_nodes_from(do_thi.nodes)
    canh_goc_con = [e for e in canh_goc if frozenset(e) != khoa_dong and frozenset(e) not in tap_moi]
    if canh_goc_con:
        nx.draw_networkx_edges(
            g_huong,
            pos,
            edgelist=canh_goc_con,
            ax=ax,
            edge_color="#93c5fd",
            width=2.4,
            style="dotted",
            arrows=True,
            arrowstyle="-|>",
            arrowsize=13,
            min_source_margin=15,
            min_target_margin=15,
        )

    if canh_moi:
        nx.draw_networkx_edges(
            g_huong,
            pos,
            edgelist=canh_moi,
            ax=ax,
            edge_color="#059669",
            width=2.8,
            arrows=True,
            arrowstyle="-|>",
            arrowsize=15,
            min_source_margin=15,
            min_target_margin=15,
        )

    _ve_nhan_trong_so(ax, do_thi, pos, {k: "#059669" for k in tap_moi}, canh_bi_dong=khoa_dong)

    dau_cuoi = {lo_trinh_goc[0], lo_trinh_goc[-1]}
    giua_moi = (set(lo_trinh_moi) - dau_cuoi) if lo_trinh_moi else set()
    node_colors, edge_colors, label_colors = [], [], {}
    for n in do_thi.nodes:
        if n in dau_cuoi:
            node_colors.append("#1e293b")
            edge_colors.append("#1e293b")
            label_colors[n] = "#ffffff"
        elif n in giua_moi:
            node_colors.append("#d1fae5")
            edge_colors.append("#059669")
            label_colors[n] = "#064e3b"
        else:
            node_colors.append("#ffffff")
            edge_colors.append("#94a3b8")
            label_colors[n] = "#334155"

    nx.draw_networkx_nodes(
        do_thi,
        pos,
        ax=ax,
        node_size=650,
        node_color=node_colors,
        edgecolors=edge_colors,
        linewidths=2.0,
    )
    for n, color in label_colors.items():
        nx.draw_networkx_labels(
            do_thi, pos, labels={n: n}, ax=ax, font_size=8.5, font_weight="bold", font_color=color
        )
    _ve_ten_toa_nha(ax, do_thi, pos)

    ax.set_title(
        f"Mô phỏng đóng lối đi {loi_di_dong[0]}–{loi_di_dong[1]} (lọc đệ quy Cypher)",
        fontsize=10.8,
        fontweight="bold",
        color="#0f172a",
        pad=8,
    )
    handles = [
        mlines.Line2D(
            [], [], color="#dc2626", linewidth=2.2, linestyle="--",
            label=f"Lối đi đóng: {loi_di_dong[0]}–{loi_di_dong[1]} (trước: {' → '.join(lo_trinh_goc)}, {tong_goc} m)",
        ),
    ]
    if lo_trinh_moi and tong_moi is not None:
        tang = tong_moi - tong_goc
        pct = (tang / tong_goc) * 100
        handles.append(
            mlines.Line2D(
                [], [], color="#059669", linewidth=2.8,
                label=f"Tuyến mới: {' → '.join(lo_trinh_moi)} ({tong_moi} m; +{tang} m / +{pct:.1f}%)",
            )
        )
    ax.legend(
        handles=handles,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.02),
        frameon=True,
        facecolor="#ffffff",
        edgecolor="#cbd5e1",
        fontsize=7.6,
    )
    ax.set_xlim(-0.7, 9.8)
    ax.set_ylim(-0.9, 7.6)
    ax.axis("off")


def bfs_duong_di_ngan_nhat(
    do_thi: dict[DinhT, list[tuple[DinhT, int]]],
    diem_dau: DinhT,
    diem_cuoi: DinhT,
) -> list[DinhT]:
    """BFS tìm đường đi qua ít cạnh nhất giữa hai đỉnh trên đồ thị không trọng số."""
    if diem_dau == diem_cuoi:
        return [diem_dau]

    da_tham: set[DinhT] = {diem_dau}
    truoc: dict[DinhT, DinhT] = {}
    hang_doi: deque[DinhT] = deque([diem_dau])

    while hang_doi:
        dinh = hang_doi.popleft()
        for lang_gieng, _ in do_thi.get(dinh, []):
            if lang_gieng in da_tham:
                continue
            da_tham.add(lang_gieng)
            truoc[lang_gieng] = dinh
            if lang_gieng == diem_cuoi:
                lo_trinh = [diem_cuoi]
                while lo_trinh[-1] != diem_dau:
                    lo_trinh.append(truoc[lo_trinh[-1]])
                lo_trinh.reverse()
                return lo_trinh
            hang_doi.append(lang_gieng)

    raise ValueError(f"Không tìm thấy đường đi từ {diem_dau} đến {diem_cuoi}.")


def duong_di_ngan_nhat(
    do_thi: dict[DinhT, list[tuple[DinhT, int]]],
    diem_dau: DinhT,
    diem_cuoi: DinhT,
) -> tuple[int, list[DinhT]]:
    """Dijkstra dùng heapq (dừng sớm khi cố định đích); trả về tổng trọng số và lộ trình."""
    khoang_cach: dict[DinhT, int] = {diem_dau: 0}
    truoc: dict[DinhT, DinhT] = {}
    hang_doi: list[tuple[int, DinhT]] = [(0, diem_dau)]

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
