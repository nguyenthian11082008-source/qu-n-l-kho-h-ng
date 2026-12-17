import sqlite3
from datetime import datetime

DB_NAME = "quan_ly_kho.db"


def get_connection():
    """Kết nối SQLite và bật kiểm tra khóa ngoại (Foreign Key)."""
    conn = sqlite3.connect(DB_NAME)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.row_factory = sqlite3.Row
    return conn


def init_database():
    """Khởi tạo cấu trúc bảng và các Trigger tự động cập nhật tồn kho."""
    conn = get_connection()
    cursor = conn.cursor()

    # 1. Bảng Sản phẩm (Products)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS SanPham (
        MaSP TEXT PRIMARY KEY,
        TenSP TEXT NOT NULL,
        DonViTinh TEXT NOT NULL,
        GiaNhap REAL NOT NULL CHECK (GiaNhap >= 0),
        GiaXuat REAL NOT NULL CHECK (GiaXuat >= 0),
        SoLuongTon INTEGER NOT NULL DEFAULT 0 CHECK (SoLuongTon >= 0)
    );
    """)

    # 2. Bảng Phiếu nhập kho (Stock-In Header)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS PhieuNhap (
        MaPN TEXT PRIMARY KEY,
        NgayNhap TEXT NOT NULL,
        NhaCungCap TEXT NOT NULL,
        GhiChu TEXT
    );
    """)

    # 3. Bảng Chi tiết phiếu nhập (Stock-In Details)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ChiTietPhieuNhap (
        ID INTEGER PRIMARY KEY AUTOINCREMENT,
        MaPN TEXT NOT NULL,
        MaSP TEXT NOT NULL,
        SoLuong INTEGER NOT NULL CHECK (SoLuong > 0),
        DonGiaNhap REAL NOT NULL CHECK (DonGiaNhap >= 0),
        FOREIGN KEY (MaPN) REFERENCES PhieuNhap(MaPN) ON DELETE CASCADE,
        FOREIGN KEY (MaSP) REFERENCES SanPham(MaSP)
    );
    """)

    # 4. Bảng Phiếu xuất kho (Stock-Out Header)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS PhieuXuat (
        MaPX TEXT PRIMARY KEY,
        NgayXuat TEXT NOT NULL,
        KhachHang_BoPhan TEXT NOT NULL,
        LyDoXuat TEXT
    );
    """)

    # 5. Bảng Chi tiết phiếu xuất (Stock-Out Details)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ChiTietPhieuXuat (
        ID INTEGER PRIMARY KEY AUTOINCREMENT,
        MaPX TEXT NOT NULL,
        MaSP TEXT NOT NULL,
        SoLuong INTEGER NOT NULL CHECK (SoLuong > 0),
        DonGiaXuat REAL NOT NULL CHECK (DonGiaXuat >= 0),
        FOREIGN KEY (MaPX) REFERENCES PhieuXuat(MaPX) ON DELETE CASCADE,
        FOREIGN KEY (MaSP) REFERENCES SanPham(MaSP)
    );
    """)

    # --- HỆ THỐNG TRIGGER TỰ ĐỘNG ---

    # Trigger 1: Tự động cộng tồn kho khi thêm chi tiết phiếu nhập
    cursor.execute("""
    CREATE TRIGGER IF NOT EXISTS trg_SauKhiNhapKho
    AFTER INSERT ON ChiTietPhieuNhap
    BEGIN
        UPDATE SanPham
        SET SoLuongTon = SoLuongTon + NEW.SoLuong
        WHERE MaSP = NEW.MaSP;
    END;
    """)

    # Trigger 2: Kiểm tra tồn kho trước khi xuất (Chặn nếu Số lượng xuất > Số lượng tồn)
    cursor.execute("""
    CREATE TRIGGER IF NOT EXISTS trg_KiemTraTruocKhiXuat
    BEFORE INSERT ON ChiTietPhieuXuat
    BEGIN
        SELECT CASE
            WHEN (SELECT SoLuongTon FROM SanPham WHERE MaSP = NEW.MaSP) < NEW.SoLuong
            THEN RAISE(ABORT, 'Lỗi: Không đủ hàng trong kho để xuất!')
        END;
    END;
    """)

    # Trigger 3: Tự động trừ tồn kho sau khi lưu chi tiết phiếu xuất
    cursor.execute("""
    CREATE TRIGGER IF NOT EXISTS trg_SauKhiXuatKho
    AFTER INSERT ON ChiTietPhieuXuat
    BEGIN
        UPDATE SanPham
        SET SoLuongTon = SoLuongTon - NEW.SoLuong
        WHERE MaSP = NEW.MaSP;
    END;
    """)

    conn.commit()
    conn.close()


def them_san_pham_mau():
    """Thêm dữ liệu sản phẩm mẫu nếu kho đang trống."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM SanPham;")
    if cursor.fetchone()[0] == 0:
        san_pham = [
            ("SP01", "Laptop Dell Inspiron 15", "Chiếc", 14500000, 16900000, 20),
            ("SP02", "Chuột không dây Logitech M331", "Cái", 220000, 310000, 50),
            ("SP03", "Bàn phím cơ Keychron K2", "Cái", 1500000, 1850000, 15),
        ]
        cursor.executemany(
            "INSERT INTO SanPham VALUES (?, ?, ?, ?, ?, ?);", san_pham
        )
        conn.commit()
    conn.close()


# =====================================================================
# NGHIỆP VỤ 1: LẬP PHIẾU NHẬP KHO (GIAO DỊCH ACID)
# =====================================================================
def lap_phieu_nhap(ma_pn, nha_cung_cap, ghi_chu, danh_sach_hang):
    """
    danh_sach_hang: list các tuple (ma_sp, so_luong, don_gia_nhap)
    Đảm bảo tính Atomicity: Lỗi ở bất kỳ dòng nào sẽ ROLLBACK toàn bộ phiếu.
    """
    conn = get_connection()
    cursor = conn.cursor()
    ngay_nhap = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    try:
        conn.execute("BEGIN TRANSACTION;")
        cursor.execute(
            "INSERT INTO PhieuNhap (MaPN, NgayNhap, NhaCungCap, GhiChu) VALUES (?, ?, ?, ?);",
            (ma_pn, ngay_nhap, nha_cung_cap, ghi_chu),
        )

        for ma_sp, so_luong, don_gia in danh_sach_hang:
            # Khi INSERT vào ChiTietPhieuNhap, Trigger trg_SauKhiNhapKho tự động cộng tồn kho
            cursor.execute(
                "INSERT INTO ChiTietPhieuNhap (MaPN, MaSP, SoLuong, DonGiaNhap) VALUES (?, ?, ?, ?);",
                (ma_pn, ma_sp, so_luong, don_gia),
            )

        conn.commit()
        print(f"[THÀNH CÔNG] Đã lưu phiếu nhập {ma_pn} và cập nhật tồn kho.")
    except sqlite3.Error as e:
        conn.rollback()
        print(f"[THẤT BẠI - ROLLBACK] Lỗi khi nhập kho ({ma_pn}): {e}")
    finally:
        conn.close()


# =====================================================================
# NGHIỆP VỤ 2: LẬP PHIẾU XUẤT KHO (GIAO DỊCH ACID + TRIGGER CHẶN ÂM KHO)
# =====================================================================
def lap_phieu_xuat(ma_px, khach_hang, ly_do, danh_sach_hang):
    """
    danh_sach_hang: list các tuple (ma_sp, so_luong, don_gia_xuat)
    Nếu một mặt hàng vượt quá tồn kho, Trigger kích hoạt ABORT và ROLLBACK toàn bộ phiếu.
    """
    conn = get_connection()
    cursor = conn.cursor()
    ngay_xuat = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    try:
        conn.execute("BEGIN TRANSACTION;")
        cursor.execute(
            "INSERT INTO PhieuXuat (MaPX, NgayXuat, KhachHang_BoPhan, LyDoXuat) VALUES (?, ?, ?, ?);",
            (ma_px, ngay_xuat, khach_hang, ly_do),
        )

        for ma_sp, so_luong, don_gia in danh_sach_hang:
            # Trigger trg_KiemTraTruocKhiXuat kiểm tra tồn kho trước,
            # sau đó trg_SauKhiXuatKho tự động trừ SoLuongTon.
            cursor.execute(
                "INSERT INTO ChiTietPhieuXuat (MaPX, MaSP, SoLuong, DonGiaXuat) VALUES (?, ?, ?, ?);",
                (ma_px, ma_sp, so_luong, don_gia),
            )

        conn.commit()
        print(f"[THÀNH CÔNG] Đã lưu phiếu xuất {ma_px} và khấu trừ tồn kho.")
    except sqlite3.Error as e:
        conn.rollback()
        print(f"[THẤT BẠI - ROLLBACK] Lỗi khi xuất kho ({ma_px}): {e}")
    finally:
        conn.close()


# =====================================================================
# NGHIỆP VỤ 3: BÁO CÁO TỒN KHO HIỆN TẠI
# =====================================================================
def xem_bao_cao_ton_kho():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT MaSP, TenSP, DonViTinh, GiaNhap, GiaXuat, SoLuongTon,
               (SoLuongTon * GiaNhap) AS GiaTriTonKho
        FROM SanPham
        ORDER BY MaSP;
    """)
    rows = cursor.fetchall()

    print("\n" + "=" * 85)
    print(f"{'MÃ SP':<8} {'TÊN SẢN PHẨM':<30} {'ĐVT':<8} {'TỒN':<8} {'GIÁ TRỊ TỒN (VNĐ)':>20}")
    print("-" * 85)
    tong_gia_tri = 0
    for r in rows:
        tong_gia_tri += r["GiaTriTonKho"]
        print(
            f"{r['MaSP']:<8} {r['TenSP']:<30} {r['DonViTinh']:<8} "
            f"{r['SoLuongTon']:<8} {r['GiaTriTonKho']:>20,.0f}"
        )
    print("-" * 85)
    print(f"{'TỔNG GIÁ TRỊ HÀNG TỒN KHO:':<57} {tong_gia_tri:>20,.0f} VNĐ")
    print("=" * 85 + "\n")
    conn.close()


# =====================================================================
# CHẠY THỬ NGHIỆM CÁC KỊCH BẢN (TEST CASES)
# =====================================================================
if __name__ == "__main__":
    init_database()
    them_san_pham_mau()

    print("--- 1. Tồn kho ban đầu ---")
    xem_bao_cao_ton_kho()

    print("--- 2. Test Nhập kho (Hợp lệ) ---")
    lap_phieu_nhap(
        ma_pn="PN20261212-01",
        nha_cung_cap="Công ty Phân phối FPT",
        ghi_chu="Nhập bổ sung lô hàng tháng 12",
        danh_sach_hang=[
            ("SP01", 5, 14500000),   # Cộng thêm 5 chiếc Laptop -> 25
            ("SP02", 20, 220000),    # Cộng thêm 20 chuột -> 70
        ],
    )
    xem_bao_cao_ton_kho()

    print("--- 3. Test Xuất kho (Hợp lệ - Luồng sự kiện chính) ---")
    lap_phieu_xuat(
        ma_px="PX20261212-01",
        khach_hang="Phòng Kỹ thuật",
        ly_do="Cấp phát thiết bị nhân viên mới",
        danh_sach_hang=[
            ("SP01", 3, 16900000),   # Trừ 3 Laptop -> còn 22
            ("SP03", 5, 1850000),    # Trừ 5 Bàn phím -> còn 10
        ],
    )
    xem_bao_cao_ton_kho()

    print("--- 4. Test Xuất kho (Luồng ngoại lệ: Xuất vượt tồn kho -> ROLLBACK) ---")
    lap_phieu_xuat(
        ma_px="PX20261212-02",
        khach_hang="Công ty ABC",
        ly_do="Xuất bán lẻ",
        danh_sach_hang=[
            ("SP01", 2, 16900000),    # Dòng 1 hợp lệ (tồn đang là 22)
            ("SP03", 999, 1850000),   # Dòng 2 vượt tồn (tồn chỉ có 10) -> Trigger báo lỗi & hủy cả phiếu!
        ],
    )
    # Kiểm tra lại: SP01 vẫn giữ nguyên 22 (không bị trừ 2 chiếc ở dòng 1 do đã ROLLBACK)
    xem_bao_cao_ton_kho()