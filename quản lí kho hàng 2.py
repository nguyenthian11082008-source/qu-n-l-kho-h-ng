import os
import csv
import hashlib
import sqlite3
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox, filedialog


def hash_password(password: str) -> str:
    """Băm mật khẩu bằng thuật toán SHA-256 theo đặc tả báo cáo."""
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


class WarehouseDB:
    """Quản lý kết nối SQLite, khởi tạo 8 bảng, 3 Trigger và dữ liệu mẫu."""

    def __init__(self, db_path="data/kho_hang.db"):
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        os.makedirs("backups", exist_ok=True)
        self.db_path = db_path
        self.init_database()

    def get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def init_database(self):
        conn = self.get_connection()
        cur = conn.cursor()

        # 1. Bảng NguoiDung (Bảng 2.3)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS NguoiDung (
                ID INTEGER PRIMARY KEY AUTOINCREMENT,
                TenDangNhap TEXT NOT NULL UNIQUE,
                MatKhauHash TEXT NOT NULL,
                HoTen TEXT NOT NULL,
                VaiTro TEXT NOT NULL CHECK(VaiTro IN ('Admin','Staff')),
                TrangThai INTEGER DEFAULT 1
            );
        """)

        # 2. Bảng DanhMuc (Bảng 2.4)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS DanhMuc (
                ID INTEGER PRIMARY KEY AUTOINCREMENT,
                TenDanhMuc TEXT NOT NULL UNIQUE,
                MoTa TEXT NULL
            );
        """)

        # 3. Bảng NhaCungCap (Bảng 2.5)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS NhaCungCap (
                ID INTEGER PRIMARY KEY AUTOINCREMENT,
                MaNCC TEXT NOT NULL UNIQUE,
                TenNCC TEXT NOT NULL,
                SoDienThoai TEXT NOT NULL,
                DiaChi TEXT NULL,
                Email TEXT NULL
            );
        """)

        # 4. Bảng SanPham (Bảng 2.6)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS SanPham (
                ID INTEGER PRIMARY KEY AUTOINCREMENT,
                MaSP TEXT NOT NULL UNIQUE,
                TenSP TEXT NOT NULL,
                DanhMucID INTEGER NOT NULL REFERENCES DanhMuc(ID),
                DonViTinh TEXT NOT NULL,
                GiaNhap REAL NOT NULL CHECK(GiaNhap >= 0),
                GiaBan REAL NOT NULL CHECK(GiaBan >= 0),
                SoLuongTon INTEGER NOT NULL DEFAULT 0 CHECK(SoLuongTon >= 0),
                TonToiThieu INTEGER NOT NULL DEFAULT 5
            );
        """)

        # 5. Bảng PhieuNhap (Bảng 2.7)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS PhieuNhap (
                ID INTEGER PRIMARY KEY AUTOINCREMENT,
                MaPhieu TEXT NOT NULL UNIQUE,
                NgayNhap TEXT NOT NULL,
                NhaCungCapID INTEGER NOT NULL REFERENCES NhaCungCap(ID),
                NguoiLapID INTEGER NOT NULL REFERENCES NguoiDung(ID),
                TongTien REAL NOT NULL DEFAULT 0
            );
        """)

        # 6. Bảng ChiTietPhieuNhap (Bảng 2.7)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS ChiTietPhieuNhap (
                ID INTEGER PRIMARY KEY AUTOINCREMENT,
                PhieuNhapID INTEGER NOT NULL REFERENCES PhieuNhap(ID),
                SanPhamID INTEGER NOT NULL REFERENCES SanPham(ID),
                SoLuong INTEGER NOT NULL CHECK(SoLuong > 0),
                DonGiaNhap REAL NOT NULL CHECK(DonGiaNhap >= 0)
            );
        """)

        # 7. Bảng PhieuXuat (Bảng 2.8)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS PhieuXuat (
                ID INTEGER PRIMARY KEY AUTOINCREMENT,
                MaPhieu TEXT NOT NULL UNIQUE,
                NgayXuat TEXT NOT NULL,
                KhachHang TEXT NOT NULL,
                NguoiLapID INTEGER NOT NULL REFERENCES NguoiDung(ID),
                TongTien REAL NOT NULL DEFAULT 0
            );
        """)

        # 8. Bảng ChiTietPhieuXuat (Bảng 2.8)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS ChiTietPhieuXuat (
                ID INTEGER PRIMARY KEY AUTOINCREMENT,
                PhieuXuatID INTEGER NOT NULL REFERENCES PhieuXuat(ID),
                SanPhamID INTEGER NOT NULL REFERENCES SanPham(ID),
                SoLuong INTEGER NOT NULL CHECK(SoLuong > 0),
                DonGiaXuat REAL NOT NULL CHECK(DonGiaXuat >= 0)
            );
        """)

        # Trigger 1: Tự động cộng tồn kho và cập nhật giá nhập mới
        cur.execute("""
            CREATE TRIGGER IF NOT EXISTS trg_SauKhiNhapHang
            AFTER INSERT ON ChiTietPhieuNhap
            BEGIN
                UPDATE SanPham
                SET SoLuongTon = SoLuongTon + NEW.SoLuong,
                    GiaNhap = NEW.DonGiaNhap
                WHERE ID = NEW.SanPhamID;
            END;
        """)

        # Trigger 2: Tự động trừ tồn kho khi thêm chi tiết phiếu xuất
        cur.execute("""
            CREATE TRIGGER IF NOT EXISTS trg_SauKhiXuatHang
            AFTER INSERT ON ChiTietPhieuXuat
            BEGIN
                UPDATE SanPham
                SET SoLuongTon = SoLuongTon - NEW.SoLuong
                WHERE ID = NEW.SanPhamID;
            END;
        """)

        # Trigger 3: Kiểm tra chặn xuất vượt quá tồn kho ở tầng CSDL
        cur.execute("""
            CREATE TRIGGER IF NOT EXISTS trg_KiemTraTonTruocKhiXuat
            BEFORE INSERT ON ChiTietPhieuXuat
            BEGIN
                SELECT CASE
                    WHEN (SELECT SoLuongTon FROM SanPham WHERE ID = NEW.SanPhamID) < NEW.SoLuong
                    THEN RAISE(ABORT, 'Loi: So luong xuat vuot qua so luong ton kho hien tai!')
                END;
            END;
        """)

        conn.commit()
        self._seed_sample_data(conn)
        conn.close()

    def _seed_sample_data(self, conn):
        """Khởi tạo dữ liệu mẫu đúng như minh họa trong Hình 3.2 - 3.7 của báo cáo."""
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM NguoiDung")
        if cur.fetchone()[0] == 0:
            cur.executemany(
                "INSERT INTO NguoiDung (TenDangNhap, MatKhauHash, HoTen, VaiTro, TrangThai) VALUES (?, ?, ?, ?, 1)",
                [
                    ("admin", hash_password("123456"), "Nguyễn Thị An (Admin)", "Admin"),
                    ("nhanvien", hash_password("123456"), "Nhân viên Kho 01", "Staff"),
                ],
            )

        cur.execute("SELECT COUNT(*) FROM DanhMuc")
        if cur.fetchone()[0] == 0:
            cur.executemany(
                "INSERT INTO DanhMuc (TenDanhMuc, MoTa) VALUES (?, ?)",
                [
                    ("Phụ kiện", "Bàn phím, chuột, dây cáp kết nối"),
                    ("Màn hình", "Màn hình máy tính văn phòng và đồ họa"),
                    ("Lưu trữ", "Ổ cứng SSD, HDD, USB"),
                ],
            )

        cur.execute("SELECT COUNT(*) FROM NhaCungCap")
        if cur.fetchone()[0] == 0:
            cur.executemany(
                "INSERT INTO NhaCungCap (MaNCC, TenNCC, SoDienThoai, DiaChi, Email) VALUES (?, ?, ?, ?, ?)",
                [
                    ("NCC01", "Công ty TNHH Tin Học Viễn Sơn", "028.3833.xxxx", "Quận 1, TP.HCM", "contact@vienson.vn"),
                    ("NCC02", "Nhà phân phối Thủy Linh", "024.3537.xxxx", "Đống Đa, Hà Nội", "sales@thuylinh.vn"),
                    ("NCC03", "Công ty CP Công Nghệ Digi", "024.3942.xxxx", "Cầu Giấy, Hà Nội", "info@digi.vn"),
                ],
            )

        cur.execute("SELECT COUNT(*) FROM SanPham")
        if cur.fetchone()[0] == 0:
            cur.executemany(
                """INSERT INTO SanPham (MaSP, TenSP, DanhMucID, DonViTinh, GiaNhap, GiaBan, SoLuongTon, TonToiThieu)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    ("SP001", "Bàn phím cơ Keychron K2", 1, "Cái", 1450000, 1790000, 24, 5),
                    ("SP002", "Màn hình Dell 24 inch", 2, "Cái", 3100000, 3650000, 12, 5),
                    ("SP003", "Ổ cứng SSD Samsung 1TB", 3, "Cái", 1850000, 2200000, 30, 8),
                    ("SP012", "Chuột không dây Logitech", 1, "Cái", 320000, 450000, 2, 10),
                    ("SP045", "Cáp HDMI 2.0 dài 3m", 1, "Sợi", 95000, 150000, 4, 15),
                ],
            )
        conn.commit()


class LoginWindow(tk.Tk):
    """Hình 3.2: Màn hình đăng nhập hệ thống."""

    def __init__(self, db: WarehouseDB):
        super().__init__()
        self.db = db
        self.title("Đăng nhập - Hệ thống Quản lý Kho hàng SQLite")
        self.geometry("420x280")
        self.resizable(False, False)
        self.configure(bg="#F4F6F9")

        frame = tk.Frame(self, bg="white", bd=1, relief="solid", padx=25, pady=20)
        frame.place(relx=0.5, rely=0.5, anchor="center", width=360, height=230)

        tk.Label(
            frame,
            text="HỆ THỐNG QUẢN LÝ KHO HÀNG",
            font=("Segoe UI", 12, "bold"),
            fg="#1E3A8A",
            bg="white",
        ).pack(pady=(0, 15))

        tk.Label(frame, text="Tên đăng nhập:", bg="white", anchor="w").pack(fill="x")
        self.entry_user = ttk.Entry(frame)
        self.entry_user.insert(0, "admin")
        self.entry_user.pack(fill="x", pady=(2, 10))

        tk.Label(frame, text="Mật khẩu:", bg="white", anchor="w").pack(fill="x")
        self.entry_pass = ttk.Entry(frame, show="*")
        self.entry_pass.insert(0, "123456")
        self.entry_pass.pack(fill="x", pady=(2, 15))
        self.entry_pass.bind("<Return>", lambda e: self.handle_login())

        btn_login = tk.Button(
            frame,
            text="ĐĂNG NHẬP",
            bg="#1D4ED8",
            fg="white",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            cursor="hand2",
            command=self.handle_login,
        )
        btn_login.pack(fill="x", ipady=5)

    def handle_login(self):
        username = self.entry_user.get().strip()
        password = self.entry_pass.get().strip()
        if not username or not password:
            messagebox.showwarning("Cảnh báo", "Vui lòng nhập đầy đủ tên đăng nhập và mật khẩu!")
            return

        conn = self.db.get_connection()
        cur = conn.cursor()
        cur.execute(
            "SELECT ID, TenDangNhap, HoTen, VaiTro FROM NguoiDung WHERE TenDangNhap=? AND MatKhauHash=? AND TrangThai=1",
            (username, hash_password(password)),
        )
        user = cur.fetchone()
        conn.close()

        if user:
            user_info = {"id": user[0], "username": user[1], "fullname": user[2], "role": user[3]}
            self.destroy()
            app = MainApplication(self.db, user_info)
            app.mainloop()
        else:
            messagebox.showerror("Lỗi đăng nhập", "Sai tên đăng nhập, mật khẩu hoặc tài khoản bị khóa!")


class MainApplication(tk.Tk):
    """Cửa sổ chính gồm Header, Sidebar điều hướng và vùng làm việc (Hình 3.2 - 3.7)."""

    def __init__(self, db: WarehouseDB, user_info: dict):
        super().__init__()
        self.db = db
        self.user = user_info
        self.title("Phần mềm Quản lý Kho hàng - SQLite 3")
        self.geometry("1120x660")
        self.minsize(1000, 600)

        self._configure_styles()
        self._build_layout()
        self.show_dashboard()

    def _configure_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("Treeview", rowheight=28, font=("Segoe UI", 9))
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"), background="#E2E8F0")

    def _build_layout(self):
        # Header Bar
        header = tk.Frame(self, bg="#1E293B", height=48)
        header.pack(side="top", fill="x")
        header.pack_propagate(False)

        tk.Label(
            header,
            text="  HỆ THỐNG QUẢN LÝ KHO HÀNG SQLITE",
            bg="#1E293B",
            fg="white",
            font=("Segoe UI", 11, "bold"),
        ).pack(side="left", padx=10)

        tk.Button(
            header,
            text="Đăng xuất",
            bg="#DC2626",
            fg="white",
            relief="flat",
            padx=10,
            cursor="hand2",
            command=self._logout,
        ).pack(side="right", padx=12, pady=9)

        tk.Label(
            header,
            text=f"Người dùng: {self.user['fullname']} ({self.user['role']})",
            bg="#1E293B",
            fg="#CBD5E1",
            font=("Segoe UI", 9),
        ).pack(side="right", padx=10)

        # Body container
        body = tk.Frame(self, bg="#F8FAFC")
        body.pack(fill="both", expand=True)

        # Sidebar
        sidebar = tk.Frame(body, bg="#0F172A", width=190)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        menu_items = [
            ("Tổng quan (Dashboard)", self.show_dashboard),
            ("Quản lý Sản phẩm", self.show_products),
            ("Nhà cung cấp", self.show_suppliers),
            ("Lập phiếu Nhập kho", self.show_import_form),
            ("Lập phiếu Xuất kho", self.show_export_form),
            ("Báo cáo & Xuất CSV", self.show_reports),
            ("Sao lưu CSDL (.db)", self.backup_database),
        ]

        for label, cmd in menu_items:
            btn = tk.Button(
                sidebar,
                text=f"  {label}",
                anchor="w",
                bg="#0F172A",
                fg="#E2E8F0",
                activebackground="#1E40AF",
                activeforeground="white",
                font=("Segoe UI", 10),
                relief="flat",
                bd=0,
                padx=12,
                pady=11,
                cursor="hand2",
                command=cmd,
            )
            btn.pack(fill="x")

        # Main Content Area
        self.content = tk.Frame(body, bg="#F8FAFC", padx=20, pady=15)
        self.content.pack(side="right", fill="both", expand=True)

    def _clear_content(self):
        for widget in self.content.winfo_children():
            widget.destroy()

    def _logout(self):
        self.destroy()
        LoginWindow(self.db).mainloop()

    @staticmethod
    def fmt_money(val):
        return f"{val:,.0f}".replace(",", ".")

    # =========================================================================
    # MÀN HÌNH 1: DASHBOARD TỔNG QUAN (HÌNH 3.2)
    # =========================================================================
    def show_dashboard(self):
        self._clear_content()
        tk.Label(
            self.content,
            text="BẢNG ĐIỀU KHIỂN TỔNG QUAN (DASHBOARD)",
            font=("Segoe UI", 13, "bold"),
            bg="#F8FAFC",
            fg="#0F172A",
        ).pack(anchor="w", pady=(0, 15))

        conn = self.db.get_connection()
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*), COALESCE(SUM(SoLuongTon * GiaNhap), 0) FROM SanPham")
        total_sku, total_value = cur.fetchone()

        cur.execute("""
            SELECT MaSP, TenSP, SoLuongTon, TonToiThieu
            FROM SanPham
            WHERE SoLuongTon <= TonToiThieu
            ORDER BY SoLuongTon ASC
        """)
        low_stock_rows = cur.fetchall()
        conn.close()

        # 3 thẻ KPI
        cards_frame = tk.Frame(self.content, bg="#F8FAFC")
        cards_frame.pack(fill="x", pady=(0, 20))

        kpis = [
            ("TỔNG MÃ HÀNG", f"{total_sku:02d} mã", "#2563EB"),
            ("GIÁ TRỊ VỐN TỒN KHO", f"{self.fmt_money(total_value)} VNĐ", "#059669"),
            ("CẢNH BÁO SẮP HẾT HÀNG", f"{len(low_stock_rows):02d} mã", "#DC2626"),
        ]

        for title, value, color in kpis:
            card = tk.Frame(cards_frame, bg="white", bd=1, relief="solid", padx=18, pady=14)
            card.pack(side="left", fill="x", expand=True, padx=6)
            tk.Label(card, text=title, font=("Segoe UI", 9, "bold"), fg="#64748B", bg="white").pack(anchor="w")
            tk.Label(card, text=value, font=("Segoe UI", 15, "bold"), fg=color, bg="white").pack(anchor="w", pady=(6, 0))

        # Bảng cảnh báo tồn tối thiểu
        tk.Label(
            self.content,
            text="DANH SÁCH CẢNH BÁO TỒN KHO DƯỚI ĐỊNH MỨC TỐI THIỂU:",
            font=("Segoe UI", 10, "bold"),
            fg="#B91C1C",
            bg="#F8FAFC",
        ).pack(anchor="w", pady=(5, 8))

        cols = ("MaSP", "TenSP", "SoLuongTon", "TonToiThieu")
        tree = ttk.Treeview(self.content, columns=cols, show="headings", height=10)
        tree.heading("MaSP", text="Mã SP")
        tree.heading("TenSP", text="Tên sản phẩm")
        tree.heading("SoLuongTon", text="Tồn hiện tại")
        tree.heading("TonToiThieu", text="Định mức tối thiểu")

        tree.column("MaSP", width=110, anchor="center")
        tree.column("TenSP", width=360)
        tree.column("SoLuongTon", width=140, anchor="center")
        tree.column("TonToiThieu", width=160, anchor="center")
        tree.pack(fill="both", expand=True)

        for row in low_stock_rows:
            tree.insert("", "end", values=row)

    # =========================================================================
    # MÀN HÌNH 2: QUẢN LÝ DANH MỤC SẢN PHẨM (HÌNH 3.3)
    # =========================================================================
    def show_products(self):
        self._clear_content()
        tk.Label(
            self.content,
            text="QUẢN LÝ DANH MỤC SẢN PHẨM",
            font=("Segoe UI", 13, "bold"),
            bg="#F8FAFC",
            fg="#0F172A",
        ).pack(anchor="w", pady=(0, 12))

        # Thanh tìm kiếm & lọc
        toolbar = tk.Frame(self.content, bg="#F8FAFC")
        toolbar.pack(fill="x", pady=(0, 10))

        tk.Label(toolbar, text="Tìm kiếm:", bg="#F8FAFC").pack(side="left")
        search_var = tk.StringVar()
        entry_search = ttk.Entry(toolbar, textvariable=search_var, width=28)
        entry_search.pack(side="left", padx=(5, 15))

        tk.Label(toolbar, text="Danh mục:", bg="#F8FAFC").pack(side="left")
        conn = self.db.get_connection()
        cur = conn.cursor()
        cur.execute("SELECT ID, TenDanhMuc FROM DanhMuc")
        categories = cur.fetchall()
        conn.close()

        cat_map = {"Tất cả": None}
        for cid, cname in categories:
            cat_map[cname] = cid

        cat_var = tk.StringVar(value="Tất cả")
        cb_cat = ttk.Combobox(toolbar, textvariable=cat_var, values=list(cat_map.keys()), state="readonly", width=18)
        cb_cat.pack(side="left", padx=5)

        cols = ("MaSP", "TenSP", "DanhMuc", "DVT", "GiaNhap", "GiaBan", "Ton", "ToiThieu")
        tree = ttk.Treeview(self.content, columns=cols, show="headings", height=13)
        headers = [
            ("MaSP", "Mã SP", 85, "center"),
            ("TenSP", "Tên sản phẩm", 240, "w"),
            ("DanhMuc", "Danh mục", 110, "center"),
            ("DVT", "ĐVT", 65, "center"),
            ("GiaNhap", "Giá nhập", 110, "e"),
            ("GiaBan", "Giá bán", 110, "e"),
            ("Ton", "Tồn kho", 75, "center"),
            ("ToiThieu", "Tối thiểu", 75, "center"),
        ]
        for col_id, title, w, anc in headers:
            tree.heading(col_id, text=title)
            tree.column(col_id, width=w, anchor=anc)
        tree.pack(fill="both", expand=True)

        def load_products(*_):
            for item in tree.get_children():
                tree.delete(item)
            kw = f"%{search_var.get().strip()}%"
            selected_cat_id = cat_map.get(cat_var.get())

            conn = self.db.get_connection()
            cur = conn.cursor()
            sql = """
                SELECT sp.MaSP, sp.TenSP, dm.TenDanhMuc, sp.DonViTinh,
                       sp.GiaNhap, sp.GiaBan, sp.SoLuongTon, sp.TonToiThieu
                FROM SanPham sp
                JOIN DanhMuc dm ON sp.DanhMucID = dm.ID
                WHERE (sp.MaSP LIKE ? OR sp.TenSP LIKE ?)
            """
            params = [kw, kw]
            if selected_cat_id is not None:
                sql += " AND sp.DanhMucID = ?"
                params.append(selected_cat_id)
            sql += " ORDER BY sp.MaSP ASC"

            cur.execute(sql, params)
            for r in cur.fetchall():
                tree.insert(
                    "",
                    "end",
                    values=(r[0], r[1], r[2], r[3], self.fmt_money(r[4]), self.fmt_money(r[5]), r[6], r[7]),
                )
            conn.close()

        search_var.trace_add("write", load_products)
        cb_cat.bind("<<ComboboxSelected>>", load_products)

        def open_product_modal(edit_masp=None):
            modal = tk.Toplevel(self)
            modal.title("Cập nhật Sản phẩm" if edit_masp else "Thêm Sản phẩm mới")
            modal.geometry("420x390")
            modal.grab_set()

            fields = {}
            labels = [
                ("MaSP", "Mã sản phẩm (VD: SP004):"),
                ("TenSP", "Tên sản phẩm:"),
                ("DonViTinh", "Đơn vị tính (Cái, Hộp...):"),
                ("GiaNhap", "Giá nhập tham chiếu:"),
                ("GiaBan", "Giá bán tham chiếu:"),
                ("SoLuongTon", "Số lượng tồn ban đầu:"),
                ("TonToiThieu", "Ngưỡng tồn tối thiểu:"),
            ]

            tk.Label(modal, text="Nhóm danh mục:").pack(anchor="w", padx=20, pady=(12, 2))
            cb_modal_cat = ttk.Combobox(modal, values=[c[1] for c in categories], state="readonly")
            if categories:
                cb_modal_cat.current(0)
            cb_modal_cat.pack(fill="x", padx=20)

            for key, text in labels:
                tk.Label(modal, text=text).pack(anchor="w", padx=20, pady=(8, 2))
                ent = ttk.Entry(modal)
                ent.pack(fill="x", padx=20)
                fields[key] = ent

            if edit_masp:
                conn = self.db.get_connection()
                cur = conn.cursor()
                cur.execute(
                    """SELECT sp.MaSP, sp.TenSP, dm.TenDanhMuc, sp.DonViTinh,
                              sp.GiaNhap, sp.GiaBan, sp.SoLuongTon, sp.TonToiThieu
                       FROM SanPham sp JOIN DanhMuc dm ON sp.DanhMucID = dm.ID
                       WHERE sp.MaSP = ?""",
                    (edit_masp,),
                )
                row = cur.fetchone()
                conn.close()
                if row:
                    fields["MaSP"].insert(0, row[0])
                    fields["MaSP"].configure(state="disabled")
                    fields["TenSP"].insert(0, row[1])
                    cb_modal_cat.set(row[2])
                    fields["DonViTinh"].insert(0, row[3])
                    fields["GiaNhap"].insert(0, str(int(row[4])))
                    fields["GiaBan"].insert(0, str(int(row[5])))
                    fields["SoLuongTon"].insert(0, str(row[6]))
                    fields["TonToiThieu"].insert(0, str(row[7]))
            else:
                fields["DonViTinh"].insert(0, "Cái")
                fields["SoLuongTon"].insert(0, "0")
                fields["TonToiThieu"].insert(0, "5")

            def save_sp():
                try:
                    masp = fields["MaSP"].get().strip()
                    tensp = fields["TenSP"].get().strip()
                    dvt = fields["DonViTinh"].get().strip()
                    gianhap = float(fields["GiaNhap"].get().strip())
                    giaban = float(fields["GiaBan"].get().strip())
                    ton = int(fields["SoLuongTon"].get().strip())
                    toithieu = int(fields["TonToiThieu"].get().strip())
                    cat_id = cat_map[cb_modal_cat.get()]

                    if not masp or not tensp or not dvt:
                        raise ValueError("Vui lòng điền đầy đủ thông tin chữ!")

                    conn = self.db.get_connection()
                    cur = conn.cursor()
                    if edit_masp:
                        cur.execute(
                            """UPDATE SanPham SET TenSP=?, DanhMucID=?, DonViTinh=?,
                               GiaNhap=?, GiaBan=?, SoLuongTon=?, TonToiThieu=? WHERE MaSP=?""",
                            (tensp, cat_id, dvt, gianhap, giaban, ton, toithieu, edit_masp),
                        )
                    else:
                        cur.execute(
                            """INSERT INTO SanPham (MaSP, TenSP, DanhMucID, DonViTinh, GiaNhap, GiaBan, SoLuongTon, TonToiThieu)
                               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                            (masp, tensp, cat_id, dvt, gianhap, giaban, ton, toithieu),
                        )
                    conn.commit()
                    conn.close()
                    modal.destroy()
                    load_products()
                except sqlite3.IntegrityError as e:
                    messagebox.showerror("Lỗi ràng buộc CSDL", f"Mã sản phẩm trùng hoặc dữ liệu âm không hợp lệ!\n{e}")
                except ValueError as e:
                    messagebox.showerror("Lỗi nhập liệu", str(e))

            tk.Button(
                modal, text="LƯU SẢN PHẨM", bg="#1D4ED8", fg="white", font=("Segoe UI", 9, "bold"), command=save_sp
            ).pack(pady=15, ipadx=15, ipady=4)

        def edit_selected():
            sel = tree.selection()
            if not sel:
                messagebox.showinfo("Thông báo", "Vui lòng chọn một sản phẩm trong bảng để sửa.")
                return
            masp = tree.item(sel[0])["values"][0]
            open_product_modal(edit_masp=masp)

        def delete_selected():
            sel = tree.selection()
            if not sel:
                messagebox.showinfo("Thông báo", "Vui lòng chọn một sản phẩm để xóa.")
                return
            masp = tree.item(sel[0])["values"][0]
            if not messagebox.askyesno("Xác nhận", f"Bạn có chắc chắn muốn xóa sản phẩm {masp}?"):
                return
            conn = self.db.get_connection()
            try:
                cur = conn.cursor()
                cur.execute("DELETE FROM SanPham WHERE MaSP = ?", (masp,))
                conn.commit()
                load_products()
                messagebox.showinfo("Thành công", f"Đã xóa sản phẩm {masp}.")
            except sqlite3.IntegrityError:
                messagebox.showerror(
                    "Không thể xóa (TC-07)",
                    "Sản phẩm này đã phát sinh lịch sử Phiếu nhập hoặc Phiếu xuất.\nHệ thống chặn xóa để bảo toàn toàn vẹn khóa ngoại!",
                )
            finally:
                conn.close()

        tk.Button(
            toolbar, text="+ Thêm mới", bg="#16A34A", fg="white", relief="flat", padx=12, command=open_product_modal
        ).pack(side="right")

        bottom_bar = tk.Frame(self.content, bg="#F8FAFC")
        bottom_bar.pack(fill="x", pady=(10, 0))
        tk.Button(bottom_bar, text="Sửa thông tin", bg="#2563EB", fg="white", padx=12, command=edit_selected).pack(
            side="left", padx=(0, 8)
        )
        tk.Button(bottom_bar, text="Xóa sản phẩm", bg="#DC2626", fg="white", padx=12, command=delete_selected).pack(
            side="left"
        )

        load_products()

    # =========================================================================
    # MÀN HÌNH 3: QUẢN LÝ NHÀ CUNG CẤP (HÌNH 3.4)
    # =========================================================================
    def show_suppliers(self):
        self._clear_content()
        top = tk.Frame(self.content, bg="#F8FAFC")
        top.pack(fill="x", pady=(0, 12))

        tk.Label(
            top, text="QUẢN LÝ NHÀ CUNG CẤP", font=("Segoe UI", 13, "bold"), bg="#F8FAFC", fg="#0F172A"
        ).pack(side="left")

        cols = ("MaNCC", "TenNCC", "SoDienThoai", "DiaChi", "Email")
        tree = ttk.Treeview(self.content, columns=cols, show="headings", height=14)
        for c, t, w in [
            ("MaNCC", "Mã NCC", 90),
            ("TenNCC", "Tên nhà cung cấp", 260),
            ("SoDienThoai", "Số điện thoại", 130),
            ("DiaChi", "Địa chỉ", 220),
            ("Email", "Email", 170),
        ]:
            tree.heading(c, text=t)
            tree.column(c, width=w)
        tree.pack(fill="both", expand=True)

        def load_ncc():
            for i in tree.get_children():
                tree.delete(i)
            conn = self.db.get_connection()
            cur = conn.cursor()
            cur.execute("SELECT MaNCC, TenNCC, SoDienThoai, COALESCE(DiaChi,''), COALESCE(Email,'') FROM NhaCungCap")
            for row in cur.fetchall():
                tree.insert("", "end", values=row)
            conn.close()

        def add_ncc_modal():
            modal = tk.Toplevel(self)
            modal.title("Thêm Nhà cung cấp mới")
            modal.geometry("400x340")
            modal.grab_set()
            entries = {}
            for k, lbl in [
                ("MaNCC", "Mã NCC (VD: NCC04):"),
                ("TenNCC", "Tên nhà cung cấp:"),
                ("SoDienThoai", "Số điện thoại:"),
                ("DiaChi", "Địa chỉ:"),
                ("Email", "Email:"),
            ]:
                tk.Label(modal, text=lbl).pack(anchor="w", padx=20, pady=(8, 2))
                e = ttk.Entry(modal)
                e.pack(fill="x", padx=20)
                entries[k] = e

            def save_ncc():
                vals = [entries[k].get().strip() for k in ("MaNCC", "TenNCC", "SoDienThoai", "DiaChi", "Email")]
                if not vals[0] or not vals[1] or not vals[2]:
                    messagebox.showwarning("Thiếu thông tin", "Mã NCC, Tên NCC và Số điện thoại là bắt buộc!")
                    return
                conn = self.db.get_connection()
                try:
                    conn.execute(
                        "INSERT INTO NhaCungCap (MaNCC, TenNCC, SoDienThoai, DiaChi, Email) VALUES (?, ?, ?, ?, ?)", vals
                    )
                    conn.commit()
                    modal.destroy()
                    load_ncc()
                except sqlite3.IntegrityError:
                    messagebox.showerror("Lỗi", "Mã nhà cung cấp đã tồn tại!")
                finally:
                    conn.close()

            tk.Button(modal, text="LƯU NHÀ CUNG CẤP", bg="#1D4ED8", fg="white", command=save_ncc).pack(pady=15, ipadx=12)

        tk.Button(
            top, text="+ Thêm NCC mới", bg="#16A34A", fg="white", relief="flat", padx=12, command=add_ncc_modal
        ).pack(side="right")
        load_ncc()

    # =========================================================================
    # MÀN HÌNH 4: LẬP PHIẾU NHẬP KHO (HÌNH 3.5)
    # =========================================================================
    def show_import_form(self):
        self._clear_content()
        tk.Label(
            self.content, text="LẬP PHIẾU NHẬP KHO", font=("Segoe UI", 13, "bold"), bg="#F8FAFC", fg="#0F172A"
        ).pack(anchor="w", pady=(0, 10))

        conn = self.db.get_connection()
        cur = conn.cursor()
        cur.execute("SELECT ID, MaNCC, TenNCC FROM NhaCungCap")
        ncc_list = cur.fetchall()
        cur.execute("SELECT ID, MaSP, TenSP, GiaNhap FROM SanPham ORDER BY MaSP")
        sp_list = cur.fetchall()
        conn.close()

        # Thông tin chung phiếu nhập
        info_box = tk.LabelFrame(self.content, text="Thông tin chứng từ nhập", bg="white", padx=12, pady=10)
        info_box.pack(fill="x", pady=(0, 10))

        ma_phieu_default = f"PN{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        tk.Label(info_box, text="Mã phiếu:", bg="white").grid(row=0, column=0, sticky="w")
        ent_maphieu = ttk.Entry(info_box, width=22)
        ent_maphieu.insert(0, ma_phieu_default)
        ent_maphieu.grid(row=0, column=1, padx=(5, 20))

        tk.Label(info_box, text="Nhà cung cấp:", bg="white").grid(row=0, column=2, sticky="w")
        ncc_map = {f"{r[1]} - {r[2]}": r[0] for r in ncc_list}
        cb_ncc = ttk.Combobox(info_box, values=list(ncc_map.keys()), state="readonly", width=35)
        if ncc_map:
            cb_ncc.current(0)
        cb_ncc.grid(row=0, column=3, padx=5)

        # Khung thêm chi tiết hàng nhập
        add_box = tk.LabelFrame(self.content, text="Thêm mặt hàng vào phiếu", bg="white", padx=12, pady=10)
        add_box.pack(fill="x", pady=(0, 10))

        sp_map = {f"{r[1]} - {r[2]}": r for r in sp_list}
        tk.Label(add_box, text="Chọn SP:", bg="white").grid(row=0, column=0)
        cb_sp = ttk.Combobox(add_box, values=list(sp_map.keys()), state="readonly", width=34)
        cb_sp.grid(row=0, column=1, padx=6)

        tk.Label(add_box, text="Số lượng:", bg="white").grid(row=0, column=2)
        ent_sl = ttk.Entry(add_box, width=10)
        ent_sl.insert(0, "10")
        ent_sl.grid(row=0, column=3, padx=6)

        tk.Label(add_box, text="Đơn giá nhập:", bg="white").grid(row=0, column=4)
        ent_gia = ttk.Entry(add_box, width=15)
        ent_gia.grid(row=0, column=5, padx=6)

        def on_sp_change(*_):
            item = sp_map.get(cb_sp.get())
            if item:
                ent_gia.delete(0, "end")
                ent_gia.insert(0, str(int(item[3])))

        cb_sp.bind("<<ComboboxSelected>>", on_sp_change)
        if sp_map:
            cb_sp.current(0)
            on_sp_change()

        # Bảng giỏ hàng nhập
        cols = ("STT", "MaSP", "TenSP", "SoLuong", "DonGia", "ThanhTien")
        tree = ttk.Treeview(self.content, columns=cols, show="headings", height=9)
        for c, t, w, anc in [
            ("STT", "STT", 50, "center"),
            ("MaSP", "Mã SP", 90, "center"),
            ("TenSP", "Tên sản phẩm", 280, "w"),
            ("SoLuong", "Số lượng", 90, "center"),
            ("DonGia", "Đơn giá nhập", 130, "e"),
            ("ThanhTien", "Thành tiền", 140, "e"),
        ]:
            tree.heading(c, text=t)
            tree.column(c, width=w, anchor=anc)
        tree.pack(fill="both", expand=True)

        cart = []  # list of (sp_id, masp, tensp, sl, gia)
        lbl_total = tk.Label(
            self.content, text="TỔNG CỘNG: 0 VNĐ", font=("Segoe UI", 11, "bold"), fg="#1E3A8A", bg="#F8FAFC"
        )
        lbl_total.pack(anchor="e", pady=8)

        def refresh_cart():
            for i in tree.get_children():
                tree.delete(i)
            total = 0
            for idx, (_, masp, tensp, sl, gia) in enumerate(cart, start=1):
                tt = sl * gia
                total += tt
                tree.insert("", "end", values=(idx, masp, tensp, sl, self.fmt_money(gia), self.fmt_money(tt)))
            lbl_total.config(text=f"TỔNG CỘNG: {self.fmt_money(total)} VNĐ")

        def add_to_cart():
            sp = sp_map.get(cb_sp.get())
            if not sp:
                return
            try:
                sl = int(ent_sl.get().strip())
                gia = float(ent_gia.get().strip())
                if sl <= 0 or gia < 0:
                    raise ValueError("Số lượng phải > 0 và đơn giá >= 0!")
                cart.append((sp[0], sp[1], sp[2], sl, gia))
                refresh_cart()
            except ValueError as e:
                messagebox.showerror("Lỗi dữ liệu (TC-04)", str(e))

        tk.Button(add_box, text="+ Thêm", bg="#0284C7", fg="white", padx=10, command=add_to_cart).grid(row=0, column=6, padx=8)

        def save_phieu_nhap():
            if not cart:
                messagebox.showwarning("Phiếu trống", "Vui lòng thêm ít nhất 1 mặt hàng vào phiếu nhập!")
                return
            maphieu = ent_maphieu.get().strip()
            ncc_id = ncc_map.get(cb_ncc.get())
            ngay_nhap = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            tong_tien = sum(item[3] * item[4] for item in cart)

            conn = self.db.get_connection()
            try:
                cur = conn.cursor()
                conn.execute("BEGIN TRANSACTION;")
                cur.execute(
                    """INSERT INTO PhieuNhap (MaPhieu, NgayNhap, NhaCungCapID, NguoiLapID, TongTien)
                       VALUES (?, ?, ?, ?, ?)""",
                    (maphieu, ngay_nhap, ncc_id, self.user["id"], tong_tien),
                )
                pn_id = cur.lastrowid
                for sp_id, _, _, sl, gia in cart:
                    # Trigger trg_SauKhiNhapHang tự động cộng tồn kho
                    cur.execute(
                        """INSERT INTO ChiTietPhieuNhap (PhieuNhapID, SanPhamID, SoLuong, DonGiaNhap)
                           VALUES (?, ?, ?, ?)""",
                        (pn_id, sp_id, sl, gia),
                    )
                conn.commit()
                messagebox.showinfo("Thành công", f"Đã lưu phiếu nhập {maphieu} và tự động cập nhật tồn kho!")
                self.show_import_form()
            except sqlite3.IntegrityError as e:
                conn.rollback()
                messagebox.showerror("Lỗi giao dịch", f"Không thể lưu phiếu nhập:\n{e}")
            finally:
                conn.close()

        btns = tk.Frame(self.content, bg="#F8FAFC")
        btns.pack(anchor="e")
        tk.Button(btns, text="Hủy phiếu", bg="#64748B", fg="white", padx=14, command=self.show_import_form).pack(
            side="left", padx=6
        )
        tk.Button(
            btns, text="LƯU PHIẾU NHẬP", bg="#16A34A", fg="white", font=("Segoe UI", 9, "bold"), padx=16, command=save_phieu_nhap
        ).pack(side="left")

    # =========================================================================
    # MÀN HÌNH 5: LẬP PHIẾU XUẤT KHO (HÌNH 3.6 & ĐOẠN MÃ 3.1)
    # =========================================================================
    def show_export_form(self):
        self._clear_content()
        tk.Label(
            self.content, text="LẬP PHIẾU XUẤT KHO", font=("Segoe UI", 13, "bold"), bg="#F8FAFC", fg="#0F172A"
        ).pack(anchor="w", pady=(0, 10))

        conn = self.db.get_connection()
        cur = conn.cursor()
        cur.execute("SELECT ID, MaSP, TenSP, SoLuongTon, GiaBan FROM SanPham ORDER BY MaSP")
        sp_list = cur.fetchall()
        conn.close()

        info_box = tk.LabelFrame(self.content, text="Thông tin chứng từ xuất", bg="white", padx=12, pady=10)
        info_box.pack(fill="x", pady=(0, 10))

        ma_px_default = f"PX{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        tk.Label(info_box, text="Mã phiếu:", bg="white").grid(row=0, column=0, sticky="w")
        ent_maphieu = ttk.Entry(info_box, width=22)
        ent_maphieu.insert(0, ma_px_default)
        ent_maphieu.grid(row=0, column=1, padx=(5, 20))

        tk.Label(info_box, text="Khách hàng / Bộ phận nhận:", bg="white").grid(row=0, column=2, sticky="w")
        ent_kh = ttk.Entry(info_box, width=38)
        ent_kh.insert(0, "Công ty TNHH Giải Pháp Số ABC")
        ent_kh.grid(row=0, column=3, padx=5)

        add_box = tk.LabelFrame(self.content, text="Chọn hàng xuất kho", bg="white", padx=12, pady=10)
        add_box.pack(fill="x", pady=(0, 10))

        sp_map = {f"{r[1]} - {r[2]} (Tồn: {r[3]})": r for r in sp_list}
        tk.Label(add_box, text="Chọn SP:", bg="white").grid(row=0, column=0)
        cb_sp = ttk.Combobox(add_box, values=list(sp_map.keys()), state="readonly", width=40)
        cb_sp.grid(row=0, column=1, padx=6)

        tk.Label(add_box, text="SL xuất:", bg="white").grid(row=0, column=2)
        ent_sl = ttk.Entry(add_box, width=10)
        ent_sl.insert(0, "2")
        ent_sl.grid(row=0, column=3, padx=6)

        tk.Label(add_box, text="Đơn giá xuất:", bg="white").grid(row=0, column=4)
        ent_gia = ttk.Entry(add_box, width=14)
        ent_gia.grid(row=0, column=5, padx=6)

        def on_sp_change(*_):
            item = sp_map.get(cb_sp.get())
            if item:
                ent_gia.delete(0, "end")
                ent_gia.insert(0, str(int(item[4])))

        cb_sp.bind("<<ComboboxSelected>>", on_sp_change)
        if sp_map:
            cb_sp.current(0)
            on_sp_change()

        cols = ("STT", "MaSP", "TenSP", "TonKho", "SLXuat", "GiaXuat", "ThanhTien")
        tree = ttk.Treeview(self.content, columns=cols, show="headings", height=9)
        for c, t, w, anc in [
            ("STT", "STT", 50, "center"),
            ("MaSP", "Mã SP", 85, "center"),
            ("TenSP", "Tên sản phẩm", 240, "w"),
            ("TonKho", "Tồn kho", 80, "center"),
            ("SLXuat", "SL xuất", 80, "center"),
            ("GiaXuat", "Giá xuất", 120, "e"),
            ("ThanhTien", "Thành tiền", 130, "e"),
        ]:
            tree.heading(c, text=t)
            tree.column(c, width=w, anchor=anc)
        tree.pack(fill="both", expand=True)

        cart = []  # (sp_id, masp, tensp, ton, sl_xuat, gia_xuat)
        lbl_total = tk.Label(
            self.content, text="TỔNG TIỀN XUẤT: 0 VNĐ", font=("Segoe UI", 11, "bold"), fg="#B91C1C", bg="#F8FAFC"
        )
        lbl_total.pack(anchor="e", pady=8)

        def refresh_cart():
            for i in tree.get_children():
                tree.delete(i)
            total = 0
            for idx, (_, masp, tensp, ton, sl, gia) in enumerate(cart, start=1):
                tt = sl * gia
                total += tt
                tree.insert("", "end", values=(idx, masp, tensp, ton, sl, self.fmt_money(gia), self.fmt_money(tt)))
            lbl_total.config(text=f"TỔNG TIỀN XUẤT: {self.fmt_money(total)} VNĐ")

        def add_to_cart():
            sp = sp_map.get(cb_sp.get())
            if not sp:
                return
            try:
                sl = int(ent_sl.get().strip())
                gia = float(ent_gia.get().strip())
                if sl <= 0 or gia < 0:
                    raise ValueError("Số lượng xuất phải > 0 và đơn giá >= 0!")
                if sl > sp[3]:
                    messagebox.showwarning(
                        "Không đủ hàng trong kho (UC-02)",
                        f"Sản phẩm {sp[1]} chỉ còn tồn {sp[3]}, không thể xuất {sl}!",
                    )
                    return
                cart.append((sp[0], sp[1], sp[2], sp[3], sl, gia))
                refresh_cart()
            except ValueError as e:
                messagebox.showerror("Lỗi dữ liệu", str(e))

        tk.Button(add_box, text="+ Thêm", bg="#0284C7", fg="white", padx=10, command=add_to_cart).grid(row=0, column=6, padx=8)

        def save_phieu_xuat():
            if not cart:
                messagebox.showwarning("Phiếu trống", "Vui lòng thêm mặt hàng cần xuất!")
                return
            kh = ent_kh.get().strip()
            if not kh:
                messagebox.showwarning("Thiếu thông tin", "Vui lòng nhập tên khách hàng hoặc bộ phận nhận!")
                return

            maphieu = ent_maphieu.get().strip()
            ngay_xuat = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            tong_tien = sum(item[4] * item[5] for item in cart)

            conn = self.db.get_connection()
            try:
                cur = conn.cursor()
                conn.execute("BEGIN TRANSACTION;")
                cur.execute(
                    """INSERT INTO PhieuXuat (MaPhieu, NgayXuat, KhachHang, NguoiLapID, TongTien)
                       VALUES (?, ?, ?, ?, ?)""",
                    (maphieu, ngay_xuat, kh, self.user["id"], tong_tien),
                )
                px_id = cur.lastrowid
                for sp_id, _, _, _, sl, gia in cart:
                    # Trigger trg_KiemTraTonTruocKhiXuat và trg_SauKhiXuatHang tự kích hoạt
                    cur.execute(
                        """INSERT INTO ChiTietPhieuXuat (PhieuXuatID, SanPhamID, SoLuong, DonGiaXuat)
                           VALUES (?, ?, ?, ?)""",
                        (px_id, sp_id, sl, gia),
                    )
                conn.commit()
                messagebox.showinfo("Thành công", f"Lưu phiếu xuất {maphieu} thành công! Tồn kho đã được khấu trừ.")
                self.show_export_form()
            except sqlite3.IntegrityError as e:
                conn.rollback()
                messagebox.showerror("Lỗi ràng buộc dữ liệu (TC-06)", str(e))
            finally:
                conn.close()

        btns = tk.Frame(self.content, bg="#F8FAFC")
        btns.pack(anchor="e")
        tk.Button(btns, text="Hủy phiếu", bg="#64748B", fg="white", padx=14, command=self.show_export_form).pack(
            side="left", padx=6
        )
        tk.Button(
            btns, text="XÁC NHẬN XUẤT", bg="#DC2626", fg="white", font=("Segoe UI", 9, "bold"), padx=16, command=save_phieu_xuat
        ).pack(side="left")

    # =========================================================================
    # MÀN HÌNH 6: BÁO CÁO TỒN KHO & XUẤT DỮ LIỆU CSV (HÌNH 3.7)
    # =========================================================================
    def show_reports(self):
        self._clear_content()
        tk.Label(
            self.content,
            text="BÁO CÁO THỐNG KÊ TỒN KHO & NHẬP XUẤT",
            font=("Segoe UI", 13, "bold"),
            bg="#F8FAFC",
            fg="#0F172A",
        ).pack(anchor="w", pady=(0, 12))

        filter_bar = tk.Frame(self.content, bg="#F8FAFC")
        filter_bar.pack(fill="x", pady=(0, 10))

        today_str = datetime.now().strftime("%Y-%m-%d")
        first_day_str = datetime.now().strftime("%Y-%m-01")

        tk.Label(filter_bar, text="Từ ngày (YYYY-MM-DD):", bg="#F8FAFC").pack(side="left")
        ent_from = ttk.Entry(filter_bar, width=14)
        ent_from.insert(0, first_day_str)
        ent_from.pack(side="left", padx=(5, 15))

        tk.Label(filter_bar, text="Đến ngày (YYYY-MM-DD):", bg="#F8FAFC").pack(side="left")
        ent_to = ttk.Entry(filter_bar, width=14)
        ent_to.insert(0, today_str)
        ent_to.pack(side="left", padx=(5, 15))

        cols = ("MaSP", "TenSP", "TonDau", "NhapKy", "XuatKy", "TonCuoi")
        tree = ttk.Treeview(self.content, columns=cols, show="headings", height=14)
        for c, t, w, anc in [
            ("MaSP", "Mã SP", 100, "center"),
            ("TenSP", "Tên sản phẩm", 300, "w"),
            ("TonDau", "Tồn đầu kỳ", 110, "center"),
            ("NhapKy", "Nhập trong kỳ", 110, "center"),
            ("XuatKy", "Xuất trong kỳ", 110, "center"),
            ("TonCuoi", "Tồn cuối hiện tại", 130, "center"),
        ]:
            tree.heading(c, text=t)
            tree.column(c, width=w, anchor=anc)
        tree.pack(fill="both", expand=True)

        current_rows = []

        def load_report():
            nonlocal current_rows
            for i in tree.get_children():
                tree.delete(i)
            d_from = f"{ent_from.get().strip()} 00:00:00"
            d_to = f"{ent_to.get().strip()} 23:59:59"

            conn = self.db.get_connection()
            cur = conn.cursor()
            cur.execute(
                """
                SELECT
                    sp.MaSP,
                    sp.TenSP,
                    sp.SoLuongTon,
                    COALESCE((
                        SELECT SUM(ct.SoLuong)
                        FROM ChiTietPhieuNhap ct
                        JOIN PhieuNhap pn ON ct.PhieuNhapID = pn.ID
                        WHERE ct.SanPhamID = sp.ID AND pn.NgayNhap BETWEEN ? AND ?
                    ), 0) AS NhapKy,
                    COALESCE((
                        SELECT SUM(ct.SoLuong)
                        FROM ChiTietPhieuXuat ct
                        JOIN PhieuXuat px ON ct.PhieuXuatID = px.ID
                        WHERE ct.SanPhamID = sp.ID AND px.NgayXuat BETWEEN ? AND ?
                    ), 0) AS XuatKy
                FROM SanPham sp
                ORDER BY sp.MaSP ASC
                """,
                (d_from, d_to, d_from, d_to),
            )
            rows = cur.fetchall()
            conn.close()

            current_rows = []
            for masp, tensp, ton_cuoi, nhap_ky, xuat_ky in rows:
                ton_dau = ton_cuoi - nhap_ky + xuat_ky
                record = (masp, tensp, ton_dau, nhap_ky, xuat_ky, ton_cuoi)
                current_rows.append(record)
                tree.insert("", "end", values=record)

        def export_csv():
            if not current_rows:
                messagebox.showinfo("Thông báo", "Không có dữ liệu báo cáo để xuất!")
                return
            file_path = filedialog.asksaveasfilename(
                defaultextension=".csv",
                filetypes=[("CSV UTF-8 (Excel)", "*.csv")],
                initialfile=f"BaoCaoTonKho_{datetime.now().strftime('%Y%m%d')}.csv",
            )
            if not file_path:
                return
            # Sử dụng utf-8-sig (UTF-8 with BOM) để Excel hiển thị chuẩn tiếng Việt theo báo cáo
            with open(file_path, mode="w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                writer.writerow(["Mã SP", "Tên sản phẩm", "Tồn đầu kỳ", "Nhập trong kỳ", "Xuất trong kỳ", "Tồn cuối"])
                writer.writerows(current_rows)
            messagebox.showinfo("Xuất file thành công", f"Đã lưu báo cáo tại:\n{file_path}")

        tk.Button(filter_bar, text="Xem báo cáo", bg="#2563EB", fg="white", padx=12, command=load_report).pack(
            side="left", padx=5
        )
        tk.Button(filter_bar, text="Xuất CSV (Excel)", bg="#16A34A", fg="white", padx=12, command=export_csv).pack(
            side="left", padx=5
        )

        load_report()

    # =========================================================================
    # CHỨC NĂNG SAO LƯU NÓNG CSDL SQLITE (ĐOẠN MÃ 3.2)
    # =========================================================================
    def backup_database(self):
        default_name = f"backups/kho_hang_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
        dest_path = filedialog.asksaveasfilename(
            initialdir="backups",
            initialfile=os.path.basename(default_name),
            defaultextension=".db",
            filetypes=[("SQLite Database", "*.db")],
        )
        if not dest_path:
            return
        source_conn = self.db.get_connection()
        dest_conn = sqlite3.connect(dest_path)
        try:
            with dest_conn:
                source_conn.backup(dest_conn)
            messagebox.showinfo("Sao lưu thành công", f"Đã sao lưu nóng toàn bộ CSDL SQLite tới:\n{dest_path}")
        finally:
            dest_conn.close()
            source_conn.close()


if __name__ == "__main__":
    database = WarehouseDB("data/kho_hang.db")
    login = LoginWindow(database)
    login.mainloop()