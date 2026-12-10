"""Bộ kiểm thử tự động xác minh toàn bộ kết quả Campus Graph (Câu 1–6 và mở rộng)."""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path

import ladybug as lb


THU_MUC_GOC = Path(__file__).resolve().parent.parent
THU_MUC_SRC = THU_MUC_GOC / "src"


def _tai_module(ten: str, tep: str):
    spec = importlib.util.spec_from_file_location(ten, THU_MUC_SRC / tep)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Không thể nạp module {tep}.")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


setup_db = _tai_module("setup_db", "01_setup_db.py")
basic_queries = _tai_module("basic_queries", "02_basic_queries.py")
shortest_path = _tai_module("shortest_path", "03_shortest_path.py")
campus_analysis = _tai_module("campus_analysis", "05_campus_analysis.py")
sql_compare = _tai_module("sql_compare", "06_sql_compare.py")
graph_utils = _tai_module("graph_utils", "graph_utils.py")


class TestCampusGraph(unittest.TestCase):
    """Kiểm thử trên bản sao cơ sở dữ liệu tạm, không ảnh hưởng dữ liệu gốc."""

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.db_path = Path(cls._tmp.name) / "test_campus.lbdb"
        cls.db = lb.Database(str(cls.db_path))
        cls.conn = lb.Connection(cls.db)
        setup_db.tao_luoc_do(cls.conn)
        setup_db.nap_du_lieu(cls.conn)

        cls.do_thi: dict[str, list[tuple[str, int]]] = defaultdict(list)
        for dau, cuoi, met in setup_db.LOI_DI:
            cls.do_thi[dau].append((cuoi, met))
            cls.do_thi[cuoi].append((dau, met))

    @classmethod
    def tearDownClass(cls) -> None:
        cls.conn.close()
        cls.db.close()
        cls._tmp.cleanup()

    def test_cau1_diem_ltdt_cao_nhat(self) -> None:
        _, cau_lenh, tham_so = basic_queries.TRUY_VAN[0]
        ket_qua = [list(dong) for dong in self.conn.execute(cau_lenh, parameters=tham_so)]
        self.assertEqual(ket_qua, [["SV02", "Trần Thị Bình", 9.5]])

    def test_cau1_khong_bo_sot_dong_diem_cao_nhat(self) -> None:
        db_tam = lb.Database(":memory:")
        conn_tam = lb.Connection(db_tam)
        try:
            setup_db.tao_luoc_do(conn_tam)
            setup_db.nap_du_lieu(conn_tam)
            # Nâng điểm LTDT của SV01 lên 9.5 để tạo trường hợp đồng hạng nhất
            conn_tam.execute(
                "MATCH (s:SinhVien {ma_sv: 'SV01'})-[h:HOC]->(m:MonHoc {ma_mon: 'LTDT'}) "
                "SET h.diem = 9.5"
            )
            _, cau_lenh, tham_so = basic_queries.TRUY_VAN[0]
            ket_qua = [list(dong) for dong in conn_tam.execute(cau_lenh, parameters=tham_so)]
            self.assertEqual(
                ket_qua,
                [["SV01", "Nguyễn Văn An", 9.5], ["SV02", "Trần Thị Bình", 9.5]],
            )
        finally:
            conn_tam.close()
            db_tam.close()

    def test_cau2_diem_trung_binh_va_thu_hang(self) -> None:
        _, cau_lenh, tham_so = basic_queries.TRUY_VAN[1]
        cac_dong = [list(dong) for dong in self.conn.execute(cau_lenh, parameters=tham_so)]
        co_hang = basic_queries.gan_thu_hang(cac_dong, chi_so_diem=2)
        self.assertEqual(
            co_hang,
            [
                [1, "SV02", "Trần Thị Bình", 9.0],
                [2, "SV06", "Vũ Thảo Phương", 8.5],
                [3, "SV01", "Nguyễn Văn An", 8.0],
                [3, "SV04", "Phạm Minh Dung", 8.0],
                [5, "SV03", "Lê Hoàng Cường", 5.33],
                [6, "SV05", "Hoàng Quốc Em", 4.83],
            ],
        )

    def test_cau3_sinh_vien_truot_mon(self) -> None:
        _, cau_lenh, tham_so = basic_queries.TRUY_VAN[2]
        ket_qua = [list(dong) for dong in self.conn.execute(cau_lenh, parameters=tham_so)]
        self.assertEqual(
            ket_qua,
            [
                ["SV05", "Hoàng Quốc Em", "Cơ sở dữ liệu", 4.5],
                ["SV05", "Hoàng Quốc Em", "Cấu trúc dữ liệu & Giải thuật", 4.0],
                ["SV03", "Lê Hoàng Cường", "Lý thuyết đồ thị", 4.0],
            ],
        )

    def test_cau4_shortest_khop_bfs(self) -> None:
        _, cau_lenh, tham_so = shortest_path.TRUY_VAN[0]
        dong = next(iter(self.conn.execute(cau_lenh, parameters=tham_so)))
        lo_trinh, so_canh, met_tung_canh, tong_met = dong
        self.assertEqual(lo_trinh, ["KTX", "A", "C"])
        self.assertEqual(so_canh, 2)
        self.assertEqual(met_tung_canh, [450, 400])
        self.assertEqual(tong_met, 850)

        lo_trinh_bfs = graph_utils.bfs_duong_di_ngan_nhat(self.do_thi, "KTX", "C")
        self.assertEqual(lo_trinh, lo_trinh_bfs)

    def test_cau5_wshortest_khop_dijkstra(self) -> None:
        _, cau_lenh, tham_so = shortest_path.TRUY_VAN[1]
        dong = next(iter(self.conn.execute(cau_lenh, parameters=tham_so)))
        lo_trinh, so_canh, met_tung_canh, tong_met = dong
        self.assertEqual(lo_trinh, ["KTX", "CT", "TV", "C"])
        self.assertEqual(so_canh, 3)
        self.assertEqual(met_tung_canh, [150, 120, 180])
        self.assertEqual(tong_met, 450)

        tong_py, lo_trinh_py = graph_utils.duong_di_ngan_nhat(self.do_thi, "KTX", "C")
        self.assertEqual(tong_met, tong_py)
        self.assertEqual(lo_trinh, lo_trinh_py)

    def test_all_shortest_va_all_wshortest_duy_nhat(self) -> None:
        _, q_all_short, p_short = shortest_path.TRUY_VAN[3]
        _, q_all_wshort, p_wshort = shortest_path.TRUY_VAN[4]
        ds_short = [list(d) for d in self.conn.execute(q_all_short, parameters=p_short)]
        ds_wshort = [list(d) for d in self.conn.execute(q_all_wshort, parameters=p_wshort)]
        self.assertEqual(ds_short, [[["KTX", "A", "C"], 2, 850]])
        self.assertEqual(ds_wshort, [[["KTX", "CT", "TV", "C"], 3, 450]])

    def test_cau6_khop_sqlite_va_dijkstra(self) -> None:
        conn_sql = sql_compare.tao_sqlite_campus()
        try:
            kq_lb = sql_compare.chay_cau6_ladybug(self.conn, "SV01", "LTDT", "KTX")
            kq_sql = sql_compare.chay_cau6_sqlite(conn_sql, "SV01", "LTDT", "KTX")
            self.assertEqual(kq_lb, kq_sql)
            self.assertEqual(kq_lb["toa_nha"], "B")
            self.assertEqual(kq_lb["phong"], "B201")
            self.assertEqual(kq_lb["lo_trinh"], ["KTX", "CT", "B"])
            self.assertEqual(kq_lb["tong_met"], 370)
        finally:
            conn_sql.close()

    def test_dinh_ly_bat_tay_va_2_lien_thong(self) -> None:
        tong_bac, so_canh = campus_analysis.kiem_tra_dinh_ly_bat_tay(self.conn)
        self.assertEqual(tong_bac, 26)
        self.assertEqual(so_canh, 13)

        bang_bac = campus_analysis.truy_van_bac_dinh_ladybug(self.conn)
        bac_theo_ma = {ma: bac for ma, _, bac in bang_bac}
        self.assertEqual(
            bac_theo_ma,
            {"B": 4, "C": 4, "TV": 4, "A": 3, "CT": 3, "KTX": 3, "TN": 3, "TD": 2},
        )

        cac_dinh, cac_canh = campus_analysis.doc_do_thi_campus(self.conn)
        self.assertEqual(campus_analysis.so_thanh_phan(cac_dinh, cac_canh), 1)
        for dinh in cac_dinh:
            self.assertEqual(
                campus_analysis.so_thanh_phan(cac_dinh, cac_canh, bo_dinh=dinh), 1
            )
        for dau, cuoi, _ in cac_canh:
            self.assertEqual(
                campus_analysis.so_thanh_phan(cac_dinh, cac_canh, bo_canh=(dau, cuoi)), 1
            )

    def test_mo_phong_dong_ct_tv_bang_bo_loc_cypher(self) -> None:
        ket_qua = campus_analysis.truy_van_wshortest_sau_khi_dong(
            self.conn, ("CT", "TV"), "KTX", "C"
        )
        self.assertIsNotNone(ket_qua)
        assert ket_qua is not None
        tong_met, lo_trinh = ket_qua
        self.assertEqual(tong_met, 530)
        self.assertEqual(lo_trinh, ["KTX", "CT", "B", "C"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
