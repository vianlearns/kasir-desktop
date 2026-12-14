from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from html import escape

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QTextDocument
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)
from sqlalchemy import func
from sqlalchemy.orm import joinedload

from . import services as svc
from .config import APP_NAME, APP_VERSION, DATABASE_PATH
from .database import SessionLocal, backup_database, restore_database, session_scope
from .models import (
    AuditLog,
    Category,
    Expense,
    InventoryMovement,
    Product,
    Purchase,
    Refund,
    RefundItem,
    Sale,
    SaleItem,
    Shift,
    Supplier,
    User,
)


def btn(text: str, primary: bool = False) -> QPushButton:
    button = QPushButton(text)
    button.setProperty("primary", primary)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button


def money_input(value: int = 0) -> QSpinBox:
    box = QSpinBox()
    box.setRange(0, 2_000_000_000)
    box.setSingleStep(1000)
    box.setValue(value)
    box.setSuffix("  Rp")
    box.setMinimumHeight(38)
    return box


def qty_input(value: float = 1.0) -> QDoubleSpinBox:
    box = QDoubleSpinBox()
    box.setRange(0.001, 1_000_000)
    box.setDecimals(3)
    box.setSingleStep(1)
    box.setValue(value)
    box.setMinimumHeight(36)
    return box


def setup_table(table: QTableWidget, headers: list[str]) -> QTableWidget:
    table.setColumnCount(len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.verticalHeader().setVisible(False)
    table.setAlternatingRowColors(True)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setShowGrid(False)
    table.setMinimumHeight(240)
    table.verticalHeader().setDefaultSectionSize(40)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
    return table


def set_rows(
    table: QTableWidget,
    rows: list[list[object]],
    hidden_cols: tuple[int, ...] = (),
    empty_text: str = "Belum ada data.",
) -> None:
    table.clearSpans()
    for c in hidden_cols:
        table.setColumnHidden(c, True)
    if not rows:
        table.setRowCount(1)
        visible_cols = [c for c in range(table.columnCount()) if not table.isColumnHidden(c)]
        if visible_cols:
            first, last = visible_cols[0], visible_cols[-1]
            item = QTableWidgetItem(empty_text)
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            item.setForeground(QColor("#6B6B6B"))
            table.setItem(0, first, item)
            if last > first:
                table.setSpan(0, first, 1, last - first + 1)
        return
    table.setRowCount(len(rows))
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            item = QTableWidgetItem(str(value))
            if c in (0, *hidden_cols):
                item.setData(Qt.ItemDataRole.UserRole, value)
            table.setItem(r, c, item)


def selected_id(table: QTableWidget) -> int | None:
    row = table.currentRow()
    if row < 0 or not table.item(row, 0):
        return None
    try:
        return int(table.item(row, 0).data(Qt.ItemDataRole.UserRole))
    except (TypeError, ValueError):
        return None


def panel(title: str | None = None) -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName("panel")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(18, 16, 18, 16)
    layout.setSpacing(12)
    if title:
        label = QLabel(title)
        label.setObjectName("sectionTitle")
        layout.addWidget(label)
    return frame, layout


def heading(title: str, subtitle: str, action: QWidget | None = None) -> tuple[QWidget, QVBoxLayout]:
    wrap = QWidget()
    layout = QVBoxLayout(wrap)
    layout.setContentsMargins(0, 0, 0, 2)
    row = QHBoxLayout()
    text_col = QVBoxLayout()
    title_label = QLabel(title)
    title_label.setObjectName("pageTitle")
    sub = QLabel(subtitle)
    sub.setObjectName("muted")
    text_col.addWidget(title_label)
    text_col.addWidget(sub)
    row.addLayout(text_col)
    row.addStretch()
    if action:
        row.addWidget(action)
    layout.addLayout(row)
    return wrap, layout


class SetupDialog(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Siapkan akun Owner")
        self.setMinimumWidth(440)
        root = QVBoxLayout(self)
        title = QLabel("Selamat datang di Kasir Desktop")
        title.setObjectName("pageTitle")
        root.addWidget(title)
        root.addWidget(QLabel("Buat akun Owner untuk mengamankan dan mengatur toko ini."))
        form = QFormLayout()
        self.name = QLineEdit()
        self.username = QLineEdit()
        self.name.setMaxLength(100)
        self.username.setMaxLength(60)
        self.password = QLineEdit()
        self.password.setMaxLength(1024)
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.repeat = QLineEdit()
        self.repeat.setMaxLength(1024)
        self.repeat.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setPlaceholderText("Minimal 8 karakter")
        form.addRow("Nama pemilik", self.name)
        form.addRow("Username", self.username)
        form.addRow("Password", self.password)
        form.addRow("Ulangi password", self.repeat)
        root.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Save)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def accept(self):
        if self.password.text() != self.repeat.text():
            QMessageBox.warning(self, "Password berbeda", "Pastikan kedua password sama.")
            return
        try:
            svc.create_owner(self.name.text(), self.username.text(), self.password.text())
        except Exception as exc:
            QMessageBox.warning(self, "Belum dapat disimpan", str(exc))
            return
        super().accept()


class LoginDialog(QDialog):
    def __init__(self):
        super().__init__()
        self.user: User | None = None
        self.setWindowTitle("Masuk · Kasir Desktop")
        self.setFixedSize(420, 410)
        root = QVBoxLayout(self)
        root.setContentsMargins(36, 34, 36, 30)
        brand = QLabel("KASIR DESKTOP")
        brand.setObjectName("brand")
        title = QLabel("Selamat datang")
        title.setObjectName("pageTitle")
        root.addWidget(brand)
        root.addSpacing(18)
        root.addWidget(title)
        root.addWidget(QLabel("Masuk untuk melanjutkan ke ruang kerja toko."))
        root.addSpacing(16)
        form = QFormLayout()
        self.username = QLineEdit()
        self.username.setPlaceholderText("Username")
        self.username.setMaxLength(60)
        self.password = QLineEdit()
        self.password.setPlaceholderText("Password")
        self.password.setMaxLength(1024)
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("Username", self.username)
        form.addRow("Password", self.password)
        root.addLayout(form)
        self.error = QLabel("")
        self.error.setObjectName("error")
        root.addWidget(self.error)
        login_button = btn("Masuk", True)
        login_button.setMinimumHeight(42)
        login_button.clicked.connect(self.try_login)
        root.addWidget(login_button)
        root.addStretch()
        root.addWidget(QLabel("Offline · Data tersimpan di komputer ini"), alignment=Qt.AlignmentFlag.AlignCenter)
        self.password.returnPressed.connect(self.try_login)
        self.username.returnPressed.connect(self.password.setFocus)

    def try_login(self):
        user = svc.login(self.username.text(), self.password.text())
        if not user:
            self.error.setText("Username atau password tidak sesuai.")
            self.password.clear()
            self.password.setFocus()
            return
        self.user = user
        super().accept()


class ProductDialog(QDialog):
    def __init__(self, parent=None, product: Product | None = None):
        super().__init__(parent)
        self.setWindowTitle("Ubah produk" if product else "Produk baru")
        self.setMinimumWidth(470)
        root = QVBoxLayout(self)
        form = QFormLayout()
        self.name, self.sku, self.barcode = QLineEdit(), QLineEdit(), QLineEdit()
        self.category = QComboBox()
        self.unit = QComboBox()
        self.unit.setEditable(True)
        self.unit.addItems(["pcs", "kg", "gram", "liter", "meter"])
        self.price, self.cost = money_input(), money_input()
        self.active = QCheckBox("Produk aktif dan dapat dijual")
        self.active.setChecked(True)
        if product and product.category_id is None:
            self.category.addItem("Tanpa kategori", None)
        with SessionLocal() as s:
            categories = s.query(Category).order_by(Category.name).all()
            for item in categories:
                if item.active or (product and item.id == product.category_id):
                    label = item.name if item.active else f"{item.name} (nonaktif)"
                    self.category.addItem(label, item.id)
        form.addRow("Nama produk *", self.name)
        form.addRow("SKU / kode produk *", self.sku)
        form.addRow("Barcode", self.barcode)
        form.addRow("Kategori", self.category)
        form.addRow("Satuan", self.unit)
        form.addRow("Harga jual", self.price)
        form.addRow("Harga modal", self.cost)
        root.addLayout(form)
        root.addWidget(self.active)
        root.addWidget(QLabel("Stok awal dan perubahan stok dicatat melalui Persediaan."))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Save)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)
        if product:
            self.name.setText(product.name)
            self.sku.setText(product.sku)
            self.barcode.setText(product.barcode or "")
            self.unit.setCurrentText(product.unit)
            self.price.setValue(product.price)
            self.cost.setValue(product.cost)
            self.active.setChecked(product.active)
            index = self.category.findData(product.category_id)
            if index >= 0:
                self.category.setCurrentIndex(index)

    def values(self):
        return {"name": self.name.text(), "sku": self.sku.text(), "barcode": self.barcode.text(),
                "category_id": self.category.currentData(), "unit": self.unit.currentText() or "pcs",
                "price": self.price.value(), "cost": self.cost.value(), "active": self.active.isChecked()}


class SupplierDialog(QDialog):
    def __init__(self, parent=None, supplier: Supplier | None = None):
        super().__init__(parent)
        self.setWindowTitle("Ubah pemasok" if supplier else "Pemasok baru")
        root = QVBoxLayout(self)
        form = QFormLayout()
        self.name, self.phone = QLineEdit(), QLineEdit()
        self.name.setMaxLength(140)
        self.phone.setMaxLength(50)
        self.address, self.notes = QTextEdit(), QTextEdit()
        self.address.setMaximumHeight(72)
        self.notes.setMaximumHeight(72)
        self.active = QCheckBox("Pemasok aktif")
        self.active.setChecked(True)
        form.addRow("Nama pemasok *", self.name)
        form.addRow("Telepon", self.phone)
        form.addRow("Alamat", self.address)
        form.addRow("Catatan", self.notes)
        root.addLayout(form)
        root.addWidget(self.active)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Save)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)
        if supplier:
            self.name.setText(supplier.name)
            self.phone.setText(supplier.phone)
            self.address.setPlainText(supplier.address)
            self.notes.setPlainText(supplier.notes)
            self.active.setChecked(supplier.active)

    def values(self):
        return {"name": self.name.text(), "phone": self.phone.text(), "address": self.address.toPlainText(), "notes": self.notes.toPlainText(), "active": self.active.isChecked()}


class PurchaseDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Catat pembelian tunai")
        self.setMinimumSize(720, 500)
        self.rows: list[dict] = []
        root = QVBoxLayout(self)
        form = QFormLayout()
        self.supplier = QComboBox()
        self.supplier.addItem("Tanpa pemasok", None)
        with SessionLocal() as s:
            for item in s.query(Supplier).filter_by(active=True).order_by(Supplier.name):
                self.supplier.addItem(item.name, item.id)
        self.product = QComboBox()
        with SessionLocal() as s:
            for item in s.query(Product).filter_by(active=True).order_by(Product.name):
                self.product.addItem(f"{item.name} · {item.sku} (stok {Decimal(item.stock):g})", item.id)
        form.addRow("Pemasok", self.supplier)
        root.addLayout(form)
        addrow = QHBoxLayout()
        self.quantity, self.cost = qty_input(), money_input()
        self.cost.setValue(0)
        addrow.addWidget(self.product, 3)
        addrow.addWidget(self.quantity, 1)
        addrow.addWidget(self.cost, 2)
        self.add_item = btn("Tambah item")
        addrow.addWidget(self.add_item)
        root.addLayout(addrow)
        self.table = setup_table(QTableWidget(), ["Produk", "Kuantitas", "Harga beli/unit", "Jumlah"])
        root.addWidget(self.table, 1)
        self.total = QLabel("Total pembelian: Rp 0")
        self.total.setObjectName("sectionTitle")
        root.addWidget(self.total, alignment=Qt.AlignmentFlag.AlignRight)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Save)
        self.save_button = buttons.button(QDialogButtonBox.StandardButton.Save)
        self.add_item.clicked.connect(self.add_product)
        self.save_button.clicked.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)
        self.refresh()

    def add_product(self):
        if self.product.currentData() is None:
            return
        self.rows.append({"product_id": self.product.currentData(), "name": self.product.currentText().split(" · ")[0], "quantity": str(self.quantity.value()), "unit_cost": self.cost.value()})
        self.refresh()

    def refresh(self):
        set_rows(self.table, [[x["name"], x["quantity"], svc.rupiah(x["unit_cost"]), svc.rupiah(svc.money(Decimal(x["quantity"])*x["unit_cost"]))] for x in self.rows])
        total = sum(svc.money(Decimal(x["quantity"])*x["unit_cost"]) for x in self.rows)
        self.total.setText(f"Total pembelian: {svc.rupiah(total)}")

    def accept(self):
        if not self.rows:
            QMessageBox.warning(self, "Item belum ada", "Tambahkan barang terlebih dahulu.")
            return
        super().accept()


class RefundDialog(QDialog):
    def __init__(self, parent, sale_id: int):
        super().__init__(parent)
        self.setWindowTitle("Refund transaksi")
        self.setMinimumSize(700, 470)
        self.sale_id = sale_id
        self.inputs: list[tuple[int, QDoubleSpinBox, QCheckBox, Decimal]] = []
        root = QVBoxLayout(self)
        root.addWidget(QLabel("Masukkan kuantitas yang direfund. Centang barang yang layak dijual kembali."))
        with SessionLocal() as s:
            self.sale = s.query(Sale).filter_by(id=sale_id).first()
            items = s.query(SaleItem).filter_by(sale_id=sale_id).all()
            self.number = self.sale.number if self.sale else ""
            already = {}
            if self.sale:
                for ri in s.query(RefundItem).join(Refund).filter(Refund.sale_id == sale_id):
                    already[ri.sale_item_id] = already.get(ri.sale_item_id, Decimal("0")) + Decimal(ri.quantity)
            self.item_rows = [(i.id, i.product_name, i.quantity, i.unit_price, Decimal(i.quantity)-already.get(i.id, Decimal("0"))) for i in items]
        table = QWidget()
        grid = QGridLayout(table)
        for c, text in enumerate(["Produk", "Terjual", "Harga", "Refund", "Layak jual"]):
            label = QLabel(text)
            label.setObjectName("muted")
            grid.addWidget(label, 0, c)
        for r, (item_id, name, sold, price, remaining) in enumerate(self.item_rows, 1):
            qty_box = QDoubleSpinBox()
            qty_box.setDecimals(3)
            qty_box.setRange(0, float(remaining))
            restock = QCheckBox()
            restock.setChecked(True)
            grid.addWidget(QLabel(name), r, 0)
            grid.addWidget(QLabel(f"{Decimal(sold):g}"), r, 1)
            grid.addWidget(QLabel(svc.rupiah(price)), r, 2)
            grid.addWidget(qty_box, r, 3)
            restock.setChecked(False)
            grid.addWidget(restock, r, 4, alignment=Qt.AlignmentFlag.AlignCenter)
            self.inputs.append((item_id, qty_box, restock, Decimal(remaining)))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(table)
        root.addWidget(scroll, 1)
        self.reason = QLineEdit()
        self.reason.setPlaceholderText("Alasan refund *")
        self.reason.setMaxLength(1000)
        root.addWidget(self.reason)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Setujui refund")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def values(self):
        return [{"sale_item_id": i, "quantity": str(q.value()), "restock": check.isChecked()} for i, q, check, _ in self.inputs if q.value() > 0]

    def accept(self):
        if not self.values() or not self.reason.text().strip():
            QMessageBox.warning(self, "Data belum lengkap", "Isi alasan dan kuantitas refund.")
            return
        super().accept()


class UserDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Tambah pengguna")
        root = QVBoxLayout(self)
        form = QFormLayout()
        self.name, self.username, self.password = QLineEdit(), QLineEdit(), QLineEdit()
        self.name.setMaxLength(100)
        self.username.setMaxLength(60)
        self.password.setMaxLength(1024)
        self.pin = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setPlaceholderText("Minimal 8 karakter")
        self.pin.setEchoMode(QLineEdit.EchoMode.Password)
        self.pin.setMaxLength(6)
        self.pin.setPlaceholderText("4–6 angka, khusus Kasir")
        self.role = QComboBox()
        self.role.addItems(["Admin", "Kasir"])
        form.addRow("Nama", self.name)
        form.addRow("Username", self.username)
        form.addRow("Password", self.password)
        form.addRow("Peran", self.role)
        form.addRow("PIN kasir", self.pin)
        root.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Save)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)


class MainWindow(QMainWindow):
    PAGES = {
        "dashboard": ("Ringkasan", "Ikhtisar operasional toko hari ini"),
        "pos": ("Kasir", "Pilih produk, atur keranjang, lalu proses pembayaran tunai"),
        "sales": ("Transaksi", "Riwayat penjualan, void, dan refund"),
        "products": ("Produk", "Kelola katalog, harga, kategori, dan status produk"),
        "inventory": ("Persediaan", "Pantau stok dan telusuri setiap pergerakan barang"),
        "purchases": ("Pembelian", "Penerimaan barang dari pemasok dan pembaruan HPP rata-rata"),
        "suppliers": ("Pemasok", "Kelola kontak dan informasi pemasok"),
        "expenses": ("Pengeluaran", "Catat biaya operasional toko"),
        "shifts": ("Shift kasir", "Buka shift, pantau kas, dan tutup shift dengan rekonsiliasi"),
        "reports": ("Laporan", "Ringkasan penjualan, HPP, laba, dan pengeluaran"),
        "users": ("Pengguna", "Atur akun dan peran pengguna aplikasi"),
        "settings": ("Pengaturan toko", "Identitas toko, pajak, dan teks struk"),
        "audit": ("Audit & backup", "Telusuri aktivitas dan kelola salinan data lokal"),
    }
    NAV_GROUPS = [
        ("RINGKASAN", (("dashboard", "Dashboard"),)),
        ("OPERASIONAL", (("pos", "Kasir"), ("sales", "Transaksi"), ("shifts", "Shift kasir"), ("expenses", "Pengeluaran"))),
        ("DATA USAHA", (("products", "Produk"), ("inventory", "Persediaan"), ("purchases", "Pembelian"), ("suppliers", "Pemasok"))),
        ("PENGELOLAAN", (("reports", "Laporan"), ("users", "Pengguna"), ("settings", "Pengaturan toko"), ("audit", "Audit & backup"))),
    ]

    def __init__(self, user: User):
        super().__init__()
        self.user = user
        self.cart: dict[int, dict] = {}
        self.tables: dict[str, QTableWidget] = {}
        self.widgets: dict[str, dict] = {}
        self.setWindowTitle(f"{APP_NAME} · {user.name}")
        self.resize(1440, 900)
        self.setMinimumSize(1180, 720)
        shell = QWidget()
        shell.setObjectName("shell")
        layout = QHBoxLayout(shell)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.sidebar = QFrame()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(232)
        side = QVBoxLayout(self.sidebar)
        side.setContentsMargins(16, 20, 16, 16)
        side.setSpacing(6)
        brand = QLabel("KASIR DESKTOP")
        brand.setObjectName("brand")
        side.addWidget(brand)
        version = QLabel(f"Versi {APP_VERSION}")
        version.setObjectName("sidebarMeta")
        side.addWidget(version)
        side.addSpacing(16)
        self.nav_buttons: dict[str, QPushButton] = {}
        allowed = self.allowed_pages()
        nav_content = QWidget()
        nav_layout = QVBoxLayout(nav_content)
        nav_layout.setContentsMargins(0, 0, 0, 0)
        nav_layout.setSpacing(3)
        for group_name, items in self.NAV_GROUPS:
            visible_items = [(key, label) for key, label in items if key in allowed]
            if not visible_items:
                continue
            group_label = QLabel(group_name)
            group_label.setObjectName("navGroupTitle")
            nav_layout.addWidget(group_label)
            for key, label in visible_items:
                b = QPushButton(label)
                b.setObjectName("navButton")
                b.setMinimumHeight(38)
                b.setCheckable(True)
                b.setCursor(Qt.CursorShape.PointingHandCursor)
                b.clicked.connect(lambda checked=False, k=key: self.show_page(k))
                self.nav_buttons[key] = b
                nav_layout.addWidget(b)
            nav_layout.addSpacing(11)
        nav_layout.addStretch()
        nav_scroll = QScrollArea()
        nav_scroll.setObjectName("navScroll")
        nav_scroll.setWidgetResizable(True)
        nav_scroll.setFrameShape(QFrame.Shape.NoFrame)
        nav_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        nav_scroll.setWidget(nav_content)
        side.addWidget(nav_scroll, 1)
        who = QLabel(f"{user.name}\n{user.role}")
        who.setObjectName("userChip")
        side.addWidget(who)
        logout = QPushButton("Keluar")
        logout.setObjectName("logoutButton")
        logout.clicked.connect(self.do_logout)
        side.addWidget(logout)
        layout.addWidget(self.sidebar)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(28, 20, 28, 24)
        content_layout.setSpacing(18)
        top = QHBoxLayout()
        self.breadcrumb = QLabel("Dashboard")
        self.breadcrumb.setObjectName("muted")
        top.addWidget(self.breadcrumb)
        top.addStretch()
        now = datetime.now()
        weekdays = ("Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu")
        months = ("Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember")
        self.clock = QLabel(f"{weekdays[now.weekday()]}, {now.day} {months[now.month - 1]} {now.year}")
        self.clock.setObjectName("muted")
        top.addWidget(self.clock)
        top.addSpacing(16)
        online = QLabel("Offline · lokal")
        online.setObjectName("statusPill")
        top.addWidget(online)
        content_layout.addLayout(top)
        self.stack = QStackedWidget()
        content_layout.addWidget(self.stack, 1)
        layout.addWidget(content, 1)
        self.setCentralWidget(shell)
        self.show_page("dashboard" if "dashboard" in allowed else "pos")

    def allowed_pages(self) -> set[str]:
        if self.user.role == "Kasir":
            return {"pos", "sales", "shifts"}
        pages = set(self.PAGES)
        if self.user.role != "Owner":
            pages.discard("users")
            pages.discard("settings")
        return pages

    def page_widget(self, key: str) -> QWidget:
        if key in self.widgets:
            return self.widgets[key]["root"]
        if key == "dashboard":
            widget = self.build_dashboard()
        elif key == "pos":
            widget = self.build_pos()
        elif key == "sales":
            widget = self.build_sales()
        elif key == "products":
            widget = self.build_products()
        elif key == "inventory":
            widget = self.build_inventory()
        elif key == "purchases":
            widget = self.build_purchases()
        elif key == "suppliers":
            widget = self.build_suppliers()
        elif key == "expenses":
            widget = self.build_expenses()
        elif key == "shifts":
            widget = self.build_shifts()
        elif key == "reports":
            widget = self.build_reports()
        elif key == "users":
            widget = self.build_users()
        elif key == "settings":
            widget = self.build_settings()
        else:
            widget = self.build_audit()
        self.stack.addWidget(widget)
        return widget

    def show_page(self, key: str):
        try:
            svc.require_role(self.user, "Owner", "Admin", "Kasir")
        except Exception as exc:
            QMessageBox.warning(self, "Sesi berakhir", f"{exc}\n\nSilakan masuk kembali.")
            self.do_logout()
            return
        if key not in self.allowed_pages():
            return
        self.breadcrumb.setText(self.PAGES[key][0])
        for name, button in self.nav_buttons.items():
            button.setChecked(name == key)
        self.stack.setCurrentWidget(self.page_widget(key))
        self.refresh_page(key)

    def base_page(self, key: str, action: QWidget | None = None):
        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)
        h, _ = heading(*self.PAGES[key], action)
        layout.addWidget(h)
        self.widgets[key] = {"root": root, "layout": layout}
        return layout

    def refresh_page(self, key: str):
        methods = {"dashboard": self.refresh_dashboard, "pos": self.refresh_pos, "sales": self.refresh_sales,
                   "products": self.refresh_products, "inventory": self.refresh_inventory, "purchases": self.refresh_purchases,
                   "suppliers": self.refresh_suppliers, "expenses": self.refresh_expenses, "shifts": self.refresh_shifts,
                   "reports": self.refresh_report, "users": self.refresh_users, "settings": self.load_settings, "audit": self.refresh_audit}
        if key in methods and key in self.widgets:
            methods[key]()

    def build_dashboard(self):
        open_pos = btn("Buka kasir", primary=True)
        open_pos.clicked.connect(lambda: self.show_page("pos"))
        layout = self.base_page("dashboard", open_pos)
        grid = QGridLayout()
        grid.setSpacing(14)
        for index, (name, label) in enumerate([("sales", "Penjualan hari ini"), ("transactions", "Transaksi hari ini"), ("profit", "Laba kotor hari ini"), ("low", "Stok perlu diperhatikan")]):
            frame, box = panel()
            small = QLabel(label)
            small.setObjectName("muted")
            value = QLabel("—")
            value.setObjectName("metric")
            box.addWidget(small)
            box.addWidget(value)
            grid.addWidget(frame, 0, index)
            self.widgets["dashboard"][name] = value
        layout.addLayout(grid)
        split = QHBoxLayout()
        recent_frame, recent = panel("Transaksi terbaru")
        self.tables["dashboard_sales"] = setup_table(QTableWidget(), ["No. transaksi", "Waktu", "Kasir", "Total", "Status"])
        recent.addWidget(self.tables["dashboard_sales"])
        low_frame, low = panel("Stok rendah")
        self.tables["dashboard_low"] = setup_table(QTableWidget(), ["Produk", "SKU", "Stok", "Satuan"])
        low.addWidget(self.tables["dashboard_low"])
        top_frame, top = panel("Produk terlaris hari ini")
        self.tables["dashboard_top"] = setup_table(QTableWidget(), ["Produk", "Terjual"])
        top.addWidget(self.tables["dashboard_top"])
        split.addWidget(recent_frame, 3)
        split.addWidget(low_frame, 2)
        split.addWidget(top_frame, 2)
        layout.addLayout(split, 1)
        self.widgets["dashboard"]["root"] = self.widgets["dashboard"]["root"]
        return self.widgets["dashboard"]["root"]

    def build_pos(self):
        layout = self.base_page("pos")
        if self.user.role == "Kasir":
            self.widgets["pos"]["shift_note"] = QLabel()
            self.widgets["pos"]["shift_note"].setObjectName("hint")
            layout.addWidget(self.widgets["pos"]["shift_note"])
        main = QHBoxLayout()
        products_frame, products_box = panel("Pilih produk")
        self.pos_search = QLineEdit()
        self.pos_search.setPlaceholderText("Cari nama, SKU, atau barcode…")
        self.pos_products = setup_table(QTableWidget(), ["ID", "Produk", "SKU", "Harga", "Stok"])
        self.pos_products.setColumnHidden(0, True)
        self.pos_products.cellDoubleClicked.connect(lambda *_: self.add_selected_product())
        self.pos_search.textChanged.connect(self.refresh_pos_products)
        products_box.addWidget(self.pos_search)
        products_box.addWidget(self.pos_products, 1)
        cart_frame, cart_box = panel("Keranjang belanja")
        cart_toolbar = QHBoxLayout()
        self.cart_qty_button = btn("Ubah kuantitas")
        self.cart_discount_button = btn("Diskon item")
        self.cart_remove_button = btn("Hapus item")
        cart_toolbar.addWidget(self.cart_qty_button)
        cart_toolbar.addWidget(self.cart_discount_button)
        cart_toolbar.addWidget(self.cart_remove_button)
        cart_box.addLayout(cart_toolbar)
        self.cart_table = setup_table(QTableWidget(), ["ID", "Produk", "Qty", "Harga", "Diskon", "Jumlah"])
        self.cart_table.setColumnHidden(0, True)
        cart_box.addWidget(self.cart_table, 1)
        pay = QGridLayout()
        self.pos_subtotal = QLabel("Rp 0")
        self.pos_discount = money_input()
        self.discount_mode = QComboBox()
        self.discount_mode.addItems(["Rp", "%"])
        discount_wrap = QWidget()
        discount_row = QHBoxLayout(discount_wrap)
        discount_row.setContentsMargins(0, 0, 0, 0)
        discount_row.addWidget(self.pos_discount, 1)
        discount_row.addWidget(self.discount_mode)
        self.pos_tax = QLabel("Rp 0")
        self.pos_total = QLabel("Rp 0")
        self.pos_total.setObjectName("metricSmall")
        self.pos_paid = money_input()
        self.pos_change = QLabel("Rp 0")
        pay.addWidget(QLabel("Subtotal"), 0, 0); pay.addWidget(self.pos_subtotal, 0, 1, alignment=Qt.AlignmentFlag.AlignRight)
        pay.addWidget(QLabel("Diskon transaksi"), 1, 0); pay.addWidget(discount_wrap, 1, 1)
        pay.addWidget(QLabel("Pajak"), 2, 0); pay.addWidget(self.pos_tax, 2, 1, alignment=Qt.AlignmentFlag.AlignRight)
        pay.addWidget(QLabel("Total bayar"), 3, 0); pay.addWidget(self.pos_total, 3, 1, alignment=Qt.AlignmentFlag.AlignRight)
        pay.addWidget(QLabel("Uang diterima"), 4, 0); pay.addWidget(self.pos_paid, 4, 1)
        pay.addWidget(QLabel("Kembalian"), 5, 0); pay.addWidget(self.pos_change, 5, 1, alignment=Qt.AlignmentFlag.AlignRight)
        cart_box.addLayout(pay)
        checkout_button = btn("Proses pembayaran tunai", True)
        checkout_button.setMinimumHeight(46)
        checkout_button.clicked.connect(self.process_checkout)
        cart_box.addWidget(checkout_button)
        self.widgets["pos"].update({"checkout": checkout_button})
        self.cart_qty_button.clicked.connect(self.edit_cart_quantity)
        self.cart_discount_button.clicked.connect(self.edit_cart_discount)
        self.cart_remove_button.clicked.connect(self.remove_cart_item)
        self.pos_discount.valueChanged.connect(self.recalculate_cart)
        self.discount_mode.currentIndexChanged.connect(self.discount_mode_changed)
        self.pos_paid.valueChanged.connect(self.recalculate_cart)
        main.addWidget(products_frame, 5)
        main.addWidget(cart_frame, 6)
        layout.addLayout(main, 1)
        return self.widgets["pos"]["root"]

    def build_sales(self):
        actions = QWidget()
        a = QHBoxLayout(actions); a.setContentsMargins(0, 0, 0, 0)
        self.sales_refund_button = btn("Refund", True)
        self.sales_void_button = btn("Void")
        a.addWidget(self.sales_refund_button); a.addWidget(self.sales_void_button)
        layout = self.base_page("sales", actions)
        self.sales_refund_button.clicked.connect(self.start_refund)
        self.sales_void_button.clicked.connect(self.start_void)
        filterrow = QHBoxLayout()
        self.sales_search = QLineEdit(); self.sales_search.setPlaceholderText("Cari nomor transaksi…")
        reload_button = btn("Muat ulang")
        reload_button.clicked.connect(self.refresh_sales)
        filterrow.addWidget(self.sales_search, 1); filterrow.addWidget(reload_button)
        layout.addLayout(filterrow)
        self.tables["sales"] = setup_table(QTableWidget(), ["ID", "Nomor", "Waktu", "Kasir", "Subtotal", "Pajak", "Total", "Status"])
        self.tables["sales"].setColumnHidden(0, True)
        layout.addWidget(self.tables["sales"], 1)
        self.sales_search.textChanged.connect(self.refresh_sales)
        return self.widgets["sales"]["root"]

    def build_products(self):
        actions = QWidget(); row = QHBoxLayout(actions); row.setContentsMargins(0, 0, 0, 0)
        self.product_search = QLineEdit(); self.product_search.setPlaceholderText("Cari nama, SKU, atau barcode…"); self.product_search.setMinimumWidth(240)
        add = btn("＋ Produk baru", True); edit = btn("Ubah produk"); category = btn("Kategori")
        row.addWidget(self.product_search); row.addWidget(add); row.addWidget(edit); row.addWidget(category)
        layout = self.base_page("products", actions)
        self.tables["products"] = setup_table(QTableWidget(), ["ID", "Produk", "SKU", "Kategori", "Harga jual", "HPP rata-rata", "Stok", "Satuan", "Status"])
        self.tables["products"].setColumnHidden(0, True)
        layout.addWidget(self.tables["products"], 1)
        add.clicked.connect(self.add_product); edit.clicked.connect(self.edit_product); category.clicked.connect(self.add_category)
        self.product_search.textChanged.connect(self.refresh_products)
        return self.widgets["products"]["root"]

    def build_inventory(self):
        actions = QWidget(); row = QHBoxLayout(actions); row.setContentsMargins(0, 0, 0, 0)
        adjust = btn("Sesuaikan stok", True); row.addWidget(adjust)
        layout = self.base_page("inventory", actions)
        adjust.clicked.connect(self.adjust_inventory)
        frame, inside = panel("Ringkasan stok")
        self.tables["inventory_products"] = setup_table(QTableWidget(), ["Produk", "SKU", "Kategori", "Stok tersedia", "Satuan", "Status"])
        inside.addWidget(self.tables["inventory_products"])
        layout.addWidget(frame, 1)
        frame2, inside2 = panel("Riwayat pergerakan terbaru")
        self.tables["movements"] = setup_table(QTableWidget(), ["Waktu", "Produk", "Jenis", "Perubahan", "Stok akhir", "Alasan", "Pengguna"])
        inside2.addWidget(self.tables["movements"])
        layout.addWidget(frame2, 1)
        return self.widgets["inventory"]["root"]

    def build_purchases(self):
        actions = QWidget(); row = QHBoxLayout(actions); row.setContentsMargins(0, 0, 0, 0)
        add = btn("＋ Catat pembelian", True); row.addWidget(add)
        layout = self.base_page("purchases", actions)
        add.clicked.connect(self.add_purchase)
        self.tables["purchases"] = setup_table(QTableWidget(), ["ID", "Nomor", "Waktu", "Pemasok", "Pencatat", "Total"])
        self.tables["purchases"].setColumnHidden(0, True)
        layout.addWidget(self.tables["purchases"], 1)
        return self.widgets["purchases"]["root"]

    def build_suppliers(self):
        actions = QWidget(); row = QHBoxLayout(actions); row.setContentsMargins(0, 0, 0, 0)
        self.supplier_search = QLineEdit(); self.supplier_search.setPlaceholderText("Cari pemasok…")
        add = btn("＋ Pemasok", True); edit = btn("Ubah pemasok")
        row.addWidget(self.supplier_search); row.addWidget(add); row.addWidget(edit)
        layout = self.base_page("suppliers", actions)
        self.tables["suppliers"] = setup_table(QTableWidget(), ["ID", "Nama", "Telepon", "Alamat", "Status"])
        self.tables["suppliers"].setColumnHidden(0, True)
        layout.addWidget(self.tables["suppliers"], 1)
        add.clicked.connect(self.add_supplier); edit.clicked.connect(self.edit_supplier)
        self.supplier_search.textChanged.connect(self.refresh_suppliers)
        return self.widgets["suppliers"]["root"]

    def build_expenses(self):
        actions = QWidget(); row = QHBoxLayout(actions); row.setContentsMargins(0, 0, 0, 0)
        add = btn("＋ Catat pengeluaran", True); row.addWidget(add)
        layout = self.base_page("expenses", actions)
        add.clicked.connect(self.add_expense)
        self.tables["expenses"] = setup_table(QTableWidget(), ["Nomor", "Waktu", "Kategori", "Deskripsi", "Nominal", "Pencatat"])
        layout.addWidget(self.tables["expenses"], 1)
        return self.widgets["expenses"]["root"]

    def build_shifts(self):
        layout = self.base_page("shifts")
        frame, inside = panel("Shift aktif")
        row = QHBoxLayout()
        self.shift_status = QLabel("Memuat status shift…"); self.shift_status.setObjectName("sectionTitle")
        self.shift_open = btn("Buka shift", True); self.shift_close = btn("Tutup shift")
        row.addWidget(self.shift_status, 1); row.addWidget(self.shift_open); row.addWidget(self.shift_close)
        inside.addLayout(row)
        self.shift_summary_label = QLabel(""); self.shift_summary_label.setObjectName("muted")
        inside.addWidget(self.shift_summary_label)
        layout.addWidget(frame)
        frame2, inside2 = panel("Riwayat shift")
        self.tables["shifts"] = setup_table(QTableWidget(), ["ID", "Kasir", "Dibuka", "Modal", "Ditutup", "Kas aktual", "Selisih"])
        self.tables["shifts"].setColumnHidden(0, True)
        inside2.addWidget(self.tables["shifts"])
        layout.addWidget(frame2, 1)
        self.shift_open.clicked.connect(self.open_shift_action)
        self.shift_close.clicked.connect(self.close_shift_action)
        return self.widgets["shifts"]["root"]

    def build_reports(self):
        layout = self.base_page("reports")
        filters = QHBoxLayout()
        self.report_start, self.report_end = QDateEdit(), QDateEdit()
        for dateedit in (self.report_start, self.report_end):
            dateedit.setCalendarPopup(True); dateedit.setDisplayFormat("dd MMM yyyy")
        self.report_start.setDate(date.today().replace(day=1)); self.report_end.setDate(date.today())
        self.report_kind = QComboBox()
        self.report_kind.addItems(["Penjualan & laba", "Produk terlaris", "Stok", "Pergerakan stok", "Pembelian", "Pengeluaran", "Shift kasir", "Refund & void"])
        run = btn("Tampilkan", True); self.report_pdf = btn("Ekspor PDF"); self.report_xlsx = btn("Ekspor Excel")
        filters.addWidget(QLabel("Periode")); filters.addWidget(self.report_start); filters.addWidget(QLabel("sampai")); filters.addWidget(self.report_end); filters.addWidget(QLabel("Laporan")); filters.addWidget(self.report_kind, 1); filters.addWidget(run); filters.addStretch(); filters.addWidget(self.report_pdf); filters.addWidget(self.report_xlsx)
        layout.addLayout(filters)
        grid = QGridLayout(); grid.setSpacing(12)
        self.report_values = {}
        for i, (key, label) in enumerate([("sales", "Penjualan sebelum refund"), ("refunds", "Refund (porsi pendapatan)"), ("net_sales", "Penjualan bersih"), ("cogs", "HPP bersih"), ("gross_profit", "Laba kotor"), ("expenses", "Pengeluaran operasional"), ("net_profit", "Laba bersih"), ("transactions", "Transaksi selesai")]):
            fr, box = panel()
            lbl = QLabel(label); lbl.setObjectName("muted")
            val = QLabel("—"); val.setObjectName("metricSmall")
            box.addWidget(lbl); box.addWidget(val)
            grid.addWidget(fr, i//4, i%4)
            self.report_values[key] = val
        layout.addLayout(grid)
        detail_frame, detail_box = panel("Rincian periode")
        self.report_details = setup_table(QTableWidget(), ["Informasi"])
        self.report_details.setMinimumHeight(300)
        detail_box.addWidget(self.report_details)
        layout.addWidget(detail_frame, 1)
        note = QLabel("Laba menghitung penjualan tanpa pajak yang dipungut, dikurangi refund, HPP setelah barang refund, dan pengeluaran operasional.")
        note.setObjectName("hint")
        layout.addWidget(note)
        layout.addStretch()
        run.clicked.connect(self.refresh_report)
        self.report_pdf.clicked.connect(lambda: self.export_report("PDF"))
        self.report_xlsx.clicked.connect(lambda: self.export_report("Excel"))
        return self.widgets["reports"]["root"]

    def build_users(self):
        actions = QWidget(); row = QHBoxLayout(actions); row.setContentsMargins(0, 0, 0, 0)
        add = btn("＋ Pengguna", True); deactivate = btn("Aktifkan / nonaktifkan")
        row.addWidget(add); row.addWidget(deactivate)
        layout = self.base_page("users", actions)
        self.tables["users"] = setup_table(QTableWidget(), ["ID", "Nama", "Username", "Peran", "Status", "Dibuat"])
        self.tables["users"].setColumnHidden(0, True)
        layout.addWidget(self.tables["users"], 1)
        add.clicked.connect(self.add_user); deactivate.clicked.connect(self.toggle_user)
        return self.widgets["users"]["root"]

    def build_settings(self):
        layout = self.base_page("settings")
        frame, form_wrap = panel("Identitas dan pajak")
        form = QFormLayout()
        self.store_name, self.store_address, self.store_phone, self.receipt_note = QLineEdit(), QLineEdit(), QLineEdit(), QLineEdit()
        self.tax_enabled = QCheckBox("Aktifkan pajak untuk transaksi berikutnya")
        self.tax_rate = QDoubleSpinBox(); self.tax_rate.setRange(0, 100); self.tax_rate.setDecimals(2); self.tax_rate.setSuffix(" %")
        form.addRow("Nama toko", self.store_name); form.addRow("Alamat", self.store_address); form.addRow("Telepon", self.store_phone); form.addRow("Catatan struk", self.receipt_note); form.addRow("Pajak", self.tax_enabled); form.addRow("Tarif pajak", self.tax_rate)
        form_wrap.addLayout(form)
        save = btn("Simpan pengaturan", True); form_wrap.addWidget(save, alignment=Qt.AlignmentFlag.AlignRight)
        layout.addWidget(frame)
        tip = QLabel("Pengaturan pajak hanya memengaruhi transaksi baru. Nilai yang tersimpan pada transaksi lama tidak berubah.")
        tip.setObjectName("hint"); layout.addWidget(tip); layout.addStretch()
        save.clicked.connect(self.save_settings)
        return self.widgets["settings"]["root"]

    def build_audit(self):
        actions = QWidget(); row = QHBoxLayout(actions); row.setContentsMargins(0, 0, 0, 0)
        backup = btn("Buat backup", True); restore = btn("Pulihkan backup")
        backup.setEnabled(self.user.role == "Owner"); restore.setEnabled(self.user.role == "Owner")
        row.addWidget(backup); row.addWidget(restore)
        layout = self.base_page("audit", actions)
        backup.clicked.connect(self.backup_action); restore.clicked.connect(self.restore_action)
        layout.addWidget(QLabel(f"Database lokal aktif: {DATABASE_PATH}"))
        self.tables["audit"] = setup_table(QTableWidget(), ["Waktu", "Pengguna", "Aktivitas", "Rincian"])
        layout.addWidget(self.tables["audit"], 1)
        return self.widgets["audit"]["root"]

    def refresh_dashboard(self):
        today = date.today()
        start = datetime.combine(today, datetime.min.time())
        end = datetime.combine(today+timedelta(days=1), datetime.min.time())
        summary = svc.make_report(today, today)
        with SessionLocal() as s:
            sales = s.query(Sale).filter(Sale.created_at >= start, Sale.created_at < end, Sale.status == "Selesai").all()
            self.widgets["dashboard"]["sales"].setText(svc.rupiah(summary["sales"]))
            self.widgets["dashboard"]["transactions"].setText(str(len(sales)))
            self.widgets["dashboard"]["profit"].setText(svc.rupiah(summary["gross_profit"]))
            low = s.query(Product).filter(Product.active.is_(True), Product.stock <= 5).order_by(Product.stock).all()
            self.widgets["dashboard"]["low"].setText(str(len(low)))
            latest = s.query(Sale).order_by(Sale.created_at.desc()).limit(8).all()
            set_rows(self.tables["dashboard_sales"], [[x.number, x.created_at.strftime("%H:%M"), x.user.name, svc.rupiah(x.total), x.status] for x in latest])
            set_rows(self.tables["dashboard_low"], [[x.name, x.sku, f"{Decimal(x.stock):g}", x.unit] for x in low[:8]])
            top = s.query(SaleItem.product_name, func.sum(SaleItem.quantity)).join(Sale).filter(Sale.created_at >= start, Sale.created_at < end, Sale.status == "Selesai").group_by(SaleItem.product_name).order_by(func.sum(SaleItem.quantity).desc()).limit(8).all()
            set_rows(self.tables["dashboard_top"], [[name, f"{Decimal(quantity):g}"] for name, quantity in top])

    def refresh_pos(self):
        self.refresh_pos_products()
        self.recalculate_cart()
        if self.user.role == "Kasir" and "shift_note" in self.widgets.get("pos", {}):
            shift = svc.current_shift(self.user.id)
            self.widgets["pos"]["shift_note"].setText("Shift aktif — transaksi tunai siap diproses." if shift else "Belum ada shift aktif. Buka shift di menu Shift kasir sebelum menjual.")

    def refresh_pos_products(self):
        if not hasattr(self, "pos_products"):
            return
        search = self.pos_search.text().strip().lower()
        with SessionLocal() as s:
            products = s.query(Product).filter_by(active=True).order_by(Product.name).all()
            products = [x for x in products if search in x.name.lower() or search in x.sku.lower() or search in (x.barcode or "").lower()]
            set_rows(
                self.pos_products,
                [[x.id, x.name, x.sku, svc.rupiah(x.price), f"{Decimal(x.stock):g} {x.unit}"] for x in products],
                (0,),
                "Produk tidak ditemukan." if search else "Belum ada produk aktif.",
            )

    def add_selected_product(self):
        pid = selected_id(self.pos_products)
        if not pid:
            return
        with SessionLocal() as s:
            product = s.get(Product, pid)
            if not product or Decimal(product.stock) <= 0:
                QMessageBox.warning(self, "Stok kosong", "Produk ini tidak memiliki stok tersedia.")
                return
            existing = self.cart.get(pid)
            existing_qty = existing["quantity"] if existing else Decimal("0")
            available = Decimal(product.stock) - existing_qty
            if available <= 0:
                QMessageBox.warning(self, "Stok tidak cukup", f"Stok tersedia {Decimal(product.stock):g} {product.unit}.")
                return
            new_qty = existing_qty + min(Decimal("1"), available)
            if existing:
                existing["quantity"] = new_qty
            else:
                self.cart[pid] = {"product_id": pid, "name": product.name, "sku": product.sku, "price": product.price,
                                  "stock": Decimal(product.stock), "unit": product.unit, "quantity": new_qty, "discount": 0}
        self.recalculate_cart()

    def edit_cart_quantity(self):
        pid = selected_id(self.cart_table)
        if pid not in self.cart:
            return
        row = self.cart[pid]
        value, ok = QInputDialog.getDouble(self, "Ubah kuantitas", f"Jumlah {row['unit']} (stok {row['stock']:g})", float(row["quantity"]), 0.001, float(row["stock"]), 3)
        if ok:
            row["quantity"] = Decimal(str(value)).quantize(Decimal("0.001"))
            self.recalculate_cart()

    def edit_cart_discount(self):
        pid = selected_id(self.cart_table)
        if pid not in self.cart:
            return
        row = self.cart[pid]
        max_amount = svc.money(Decimal(row["price"])*row["quantity"])
        mode, ok = QInputDialog.getItem(self, "Jenis diskon produk", "Terapkan diskon sebagai:", ["Nominal rupiah", "Persentase"], 0, False)
        if not ok:
            return
        if mode == "Persentase":
            percent, ok = QInputDialog.getDouble(self, "Diskon produk", "Persentase diskon", 0, 0, 100, 2)
            value = svc.money(Decimal(max_amount)*Decimal(str(percent))/Decimal(100)) if ok else 0
        else:
            value, ok = QInputDialog.getInt(self, "Diskon produk", "Diskon nominal rupiah untuk baris ini", row["discount"], 0, max_amount, 1000)
        if ok:
            row["discount"] = value
            self.recalculate_cart()

    def remove_cart_item(self):
        pid = selected_id(self.cart_table)
        if pid in self.cart:
            self.cart.pop(pid)
            self.recalculate_cart()

    def discount_mode_changed(self, _index: int | None = None):
        if self.discount_mode.currentText() == "%":
            self.pos_discount.setRange(0, 100)
            self.pos_discount.setSuffix(" %")
        else:
            self.pos_discount.setRange(0, 2_000_000_000)
            self.pos_discount.setSuffix("  Rp")
        self.recalculate_cart()

    def recalculate_cart(self):
        if not hasattr(self, "cart_table"):
            return
        rows, subtotal, item_discount = [], 0, 0
        for pid, row in self.cart.items():
            line = svc.money(Decimal(row["price"])*row["quantity"])
            discount = min(line, row["discount"])
            subtotal += line; item_discount += discount
            rows.append([pid, row["name"], f"{row['quantity']:g}", svc.rupiah(row["price"]), svc.rupiah(discount), svc.rupiah(line-discount)])
        set_rows(self.cart_table, rows, (0,))
        discount_base = max(0, subtotal-item_discount)
        if self.discount_mode.currentText() == "%":
            transaction_discount = svc.money(Decimal(discount_base)*Decimal(min(100, self.pos_discount.value()))/Decimal(100))
        else:
            transaction_discount = min(self.pos_discount.value(), discount_base)
        taxable = max(0, subtotal-item_discount-transaction_discount)
        with SessionLocal() as s:
            enabled = svc.setting(s, "tax_enabled", "false") == "true"
            rate = Decimal(svc.setting(s, "tax_rate", "0") or "0") if enabled else Decimal("0")
            tax = svc.money(Decimal(taxable)*rate/Decimal(100))
        total = taxable+tax
        self.pos_subtotal.setText(svc.rupiah(subtotal))
        self.pos_tax.setText(f"{svc.rupiah(tax)} · {rate:g}%" if rate else svc.rupiah(0))
        self.pos_total.setText(svc.rupiah(total))
        self.pos_change.setText(svc.rupiah(max(0, self.pos_paid.value()-total)))

    def process_checkout(self):
        if not self.cart:
            QMessageBox.information(self, "Keranjang kosong", "Tambahkan produk sebelum memproses pembayaran.")
            return
        if self.user.role == "Kasir":
            if not svc.current_shift(self.user.id):
                QMessageBox.warning(self, "Shift belum dibuka", "Buka shift kasir sebelum memproses penjualan.")
                return
            pin, ok = QInputDialog.getText(self, "Konfirmasi kasir", "Masukkan PIN kasir untuk menyelesaikan pembayaran:", QLineEdit.EchoMode.Password)
            if not ok:
                return
            if not svc.verify_cashier_pin(self.user, pin):
                QMessageBox.warning(self, "PIN tidak valid", "PIN salah atau sementara terkunci. Coba kembali beberapa saat lagi.")
                return
        try:
            discount_base = sum(svc.money(Decimal(row["price"])*row["quantity"])-row["discount"] for row in self.cart.values())
            discount_base = max(0, discount_base)
            tx_discount = svc.money(Decimal(discount_base)*Decimal(min(100, self.pos_discount.value()))/Decimal(100)) if self.discount_mode.currentText() == "%" else self.pos_discount.value()
            sale, summary = svc.checkout(self.user, list(self.cart.values()), self.pos_paid.value(), tx_discount)
        except Exception as exc:
            QMessageBox.warning(self, "Transaksi belum diproses", str(exc))
            return
        self.cart.clear(); self.pos_paid.setValue(0); self.pos_discount.setValue(0)
        self.refresh_pos()
        self.show_receipt(sale.id)

    def show_receipt(self, sale_id: int):
        with SessionLocal() as s:
            sale = s.query(Sale).filter_by(id=sale_id).first()
            items = s.query(SaleItem).filter_by(sale_id=sale_id).all()
            store = svc.setting(s, "store_name", "Toko Saya")
            address = svc.setting(s, "store_address", "")
            phone = svc.setting(s, "store_phone", "")
            note = svc.setting(s, "receipt_note", "Terima kasih telah berbelanja")
            if not sale:
                QMessageBox.warning(self, "Transaksi tidak ditemukan", "Data transaksi tidak tersedia untuk dibuatkan struk.")
                return
            title = sale.number
            date_text = sale.created_at.strftime("%d/%m/%Y %H:%M")
            total, paid, change, tax = sale.total, sale.paid, sale.change, sale.tax
            cashier = sale.user.name
            html = f"<h2 style='text-align:center'>{escape(store)}</h2><p style='text-align:center'>{escape(address)}<br>{escape(phone)}</p><p>{escape(title)}<br>{date_text}<br>Kasir: {escape(cashier)}</p><hr><table width='100%'>"
            for item in items:
                html += f"<tr><td>{escape(item.product_name)} × {Decimal(item.quantity):g}<br><small>Harga {svc.rupiah(item.unit_price)} · Diskon {svc.rupiah(item.discount)}</small></td><td align='right'>{svc.rupiah(item.line_total)}</td></tr>"
            safe_note = escape(note).replace("\n", "<br>")
            html += (f"</table><hr><p>Subtotal: {svc.rupiah(sale.subtotal)}<br>Diskon produk: {svc.rupiah(sale.item_discount)}"
                     f"<br>Diskon transaksi: {svc.rupiah(sale.transaction_discount)}<br>Pajak: {svc.rupiah(tax)}"
                     f"<br><b>Total: {svc.rupiah(total)}</b><br>Tunai: {svc.rupiah(paid)}<br>Kembalian: {svc.rupiah(change)}</p>"
                     f"<p style='text-align:center'>{safe_note}</p>")
        dialog = QDialog(self); dialog.setWindowTitle("Pratinjau struk"); dialog.resize(520, 650)
        box = QVBoxLayout(dialog)
        preview = QTextBrowser(); preview.setHtml(html); box.addWidget(preview, 1)
        buttons = QHBoxLayout(); save = btn("Simpan PDF", True); print_btn = btn("Cetak A4"); close = btn("Selesai")
        buttons.addWidget(save); buttons.addWidget(print_btn); buttons.addStretch(); buttons.addWidget(close); box.addLayout(buttons)
        def save_pdf():
            path, _ = QFileDialog.getSaveFileName(dialog, "Simpan struk", f"{title}.pdf", "PDF (*.pdf)")
            if path:
                try:
                    svc.create_receipt_pdf(path, sale_id)
                    QMessageBox.information(dialog, "Struk tersimpan", f"File disimpan di:\n{path}")
                except Exception as exc:
                    QMessageBox.warning(dialog, "Struk gagal disimpan", str(exc))
        def print_receipt():
            try:
                printer = QPrinter(QPrinter.PrinterMode.HighResolution)
                printer.setPageSize(QPrinter.PageSize.A4)
                print_dialog = QPrintDialog(printer, dialog)
                if print_dialog.exec() == QDialog.DialogCode.Accepted:
                    QTextDocument(preview.toHtml()).print(printer)
            except Exception as exc:
                QMessageBox.warning(dialog, "Cetak struk gagal", str(exc))
        save.clicked.connect(save_pdf); print_btn.clicked.connect(print_receipt); close.clicked.connect(dialog.accept)
        dialog.exec()

    def refresh_sales(self):
        if "sales" not in self.tables:
            return
        search = self.sales_search.text().lower().strip() if hasattr(self, "sales_search") else ""
        with SessionLocal() as s:
            q = s.query(Sale).order_by(Sale.created_at.desc())
            if self.user.role == "Kasir":
                shift = s.query(Shift).filter_by(user_id=self.user.id, closed_at=None).first()
                if shift:
                    q = q.filter(Sale.shift_id == shift.id)
                else:
                    q = q.filter(Sale.user_id == self.user.id)
            rows = q.limit(300).all()
            rows = [x for x in rows if search in x.number.lower()]
            set_rows(self.tables["sales"], [[x.id, x.number, x.created_at.strftime("%d/%m/%Y %H:%M"), x.user.name,
                                              svc.rupiah(x.subtotal), svc.rupiah(x.tax), svc.rupiah(x.total), x.status] for x in rows], (0,))
        allowed = self.user.role in ("Owner", "Admin")
        self.sales_refund_button.setEnabled(allowed); self.sales_void_button.setEnabled(allowed)

    def start_refund(self):
        sale_id = selected_id(self.tables["sales"])
        if not sale_id:
            QMessageBox.information(self, "Pilih transaksi", "Pilih transaksi yang akan direfund.")
            return
        dialog = RefundDialog(self, sale_id)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                result = svc.refund_items(self.user, sale_id, dialog.values(), dialog.reason.text())
                QMessageBox.information(self, "Refund disetujui", f"{result.number}\nNilai tunai: {svc.rupiah(result.amount)}")
                self.refresh_sales()
            except Exception as exc:
                QMessageBox.warning(self, "Refund gagal", str(exc))

    def start_void(self):
        sale_id = selected_id(self.tables["sales"])
        if not sale_id:
            QMessageBox.information(self, "Pilih transaksi", "Pilih transaksi yang akan dibatalkan.")
            return
        reason, ok = QInputDialog.getText(self, "Void transaksi", "Alasan pembatalan:")
        if not ok:
            return
        if QMessageBox.question(self, "Konfirmasi void", "Stok transaksi akan dikembalikan dan riwayat tetap disimpan. Lanjutkan?") != QMessageBox.StandardButton.Yes:
            return
        try:
            svc.void_sale(self.user, sale_id, reason)
            self.refresh_sales()
        except Exception as exc:
            QMessageBox.warning(self, "Void gagal", str(exc))

    def refresh_products(self):
        if "products" not in self.tables:
            return
        search = self.product_search.text().lower().strip() if hasattr(self, "product_search") else ""
        with SessionLocal() as s:
            products = s.query(Product).order_by(Product.name).all()
            products = [p for p in products if search in p.name.lower() or search in p.sku.lower() or search in (p.barcode or "").lower()]
            set_rows(self.tables["products"], [[p.id, p.name, p.sku, p.category.name if p.category else "—", svc.rupiah(p.price), svc.rupiah(p.cost), f"{Decimal(p.stock):g}", p.unit, "Aktif" if p.active else "Nonaktif"] for p in products], (0,))

    def add_product(self):
        dialog = ProductDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                svc.create_product(self.user, dialog.values())
                self.refresh_products()
            except Exception as exc:
                QMessageBox.warning(self, "Produk belum tersimpan", str(exc))

    def edit_product(self):
        pid = selected_id(self.tables["products"])
        if not pid:
            QMessageBox.information(self, "Pilih produk", "Pilih produk yang akan diubah.")
            return
        with SessionLocal() as s:
            product = s.get(Product, pid)
            if not product:
                QMessageBox.warning(self, "Produk tidak ditemukan", "Muat ulang daftar produk sebelum mengubahnya.")
                return
            dialog = ProductDialog(self, product)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                svc.create_product(self.user, dialog.values(), pid)
                self.refresh_products()
            except Exception as exc:
                QMessageBox.warning(self, "Produk belum tersimpan", str(exc))

    def add_category(self):
        name, ok = QInputDialog.getText(self, "Kategori produk", "Nama kategori baru:")
        if ok:
            try:
                svc.create_category(self.user, name)
                QMessageBox.information(self, "Kategori tersimpan", "Kategori siap dipilih saat membuat produk.")
            except Exception as exc:
                QMessageBox.warning(self, "Kategori belum tersimpan", str(exc))

    def refresh_inventory(self):
        if "inventory_products" not in self.tables:
            return
        with SessionLocal() as s:
            products = s.query(Product).order_by(Product.name).all()
            set_rows(self.tables["inventory_products"], [[p.id, p.name, p.sku, p.category.name if p.category else "—", f"{Decimal(p.stock):g}", p.unit, "Aktif" if p.active else "Nonaktif"] for p in products], (0,))
            movements = s.query(InventoryMovement).options(joinedload(InventoryMovement.product), joinedload(InventoryMovement.user)).order_by(InventoryMovement.created_at.desc()).limit(120).all()
            set_rows(self.tables["movements"], [[m.created_at.strftime("%d/%m/%Y %H:%M"), m.product.name, m.kind, f"{Decimal(m.quantity):+g}", f"{Decimal(m.stock_after):g}", m.reason, m.user.name] for m in movements])

    def adjust_inventory(self):
        with SessionLocal() as s:
            products = s.query(Product).order_by(Product.name).all()
            options = [(f"{p.name} · {p.sku} · stok {Decimal(p.stock):g} {p.unit}", p.id, Decimal(p.stock)) for p in products]
        if not options:
            QMessageBox.information(self, "Belum ada produk", "Buat produk sebelum menyesuaikan stok.")
            return
        choice, ok = QInputDialog.getItem(self, "Pilih produk", "Produk:", [x[0] for x in options], 0, False)
        if not ok: return
        _, pid, old = next(x for x in options if x[0] == choice)
        val, ok = QInputDialog.getDouble(self, "Stok akhir", "Jumlah stok baru:", float(old), 0, 1_000_000, 3)
        if not ok: return
        reason, ok = QInputDialog.getText(self, "Alasan penyesuaian", "Contoh: stok awal / hasil pemeriksaan fisik:")
        if not ok: return
        try:
            svc.adjust_stock(self.user, pid, Decimal(str(val)), reason)
            self.refresh_inventory()
        except Exception as exc:
            QMessageBox.warning(self, "Stok belum diubah", str(exc))

    def refresh_purchases(self):
        if "purchases" not in self.tables: return
        with SessionLocal() as s:
            rows = s.query(Purchase).order_by(Purchase.created_at.desc()).limit(200).all()
            set_rows(self.tables["purchases"], [[p.id, p.number, p.created_at.strftime("%d/%m/%Y %H:%M"), p.supplier.name if p.supplier else "—", p.user.name, svc.rupiah(p.total)] for p in rows], (0,))

    def add_purchase(self):
        dialog = PurchaseDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                result = svc.create_purchase(self.user, dialog.supplier.currentData(), dialog.rows)
                QMessageBox.information(self, "Pembelian tersimpan", f"{result.number}\n{svc.rupiah(result.total)}\nStok dan HPP rata-rata telah diperbarui.")
                self.refresh_purchases()
            except Exception as exc:
                QMessageBox.warning(self, "Pembelian gagal", str(exc))

    def refresh_suppliers(self):
        if "suppliers" not in self.tables: return
        search = self.supplier_search.text().lower().strip() if hasattr(self, "supplier_search") else ""
        with SessionLocal() as s:
            rows = s.query(Supplier).order_by(Supplier.name).all()
            rows = [x for x in rows if search in x.name.lower() or search in (x.phone or "").lower()]
            set_rows(self.tables["suppliers"], [[x.id, x.name, x.phone or "—", x.address or "—", "Aktif" if x.active else "Nonaktif"] for x in rows], (0,))

    def add_supplier(self):
        dialog = SupplierDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            try:
                svc.create_supplier(self.user, dialog.values()); self.refresh_suppliers()
            except Exception as exc: QMessageBox.warning(self, "Pemasok belum tersimpan", str(exc))

    def edit_supplier(self):
        sid = selected_id(self.tables["suppliers"])
        if not sid: return
        with SessionLocal() as s: supplier = s.get(Supplier, sid); dialog = SupplierDialog(self, supplier)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            try: svc.create_supplier(self.user, dialog.values(), sid); self.refresh_suppliers()
            except Exception as exc: QMessageBox.warning(self, "Pemasok belum tersimpan", str(exc))

    def refresh_expenses(self):
        if "expenses" not in self.tables: return
        with SessionLocal() as s:
            rows = s.query(Expense).order_by(Expense.created_at.desc()).limit(300).all()
            set_rows(self.tables["expenses"], [[x.number, x.created_at.strftime("%d/%m/%Y %H:%M"), x.category, x.description, svc.rupiah(x.amount), x.user.name] for x in rows])

    def add_expense(self):
        dialog = QDialog(self); dialog.setWindowTitle("Catat pengeluaran operasional")
        root = QVBoxLayout(dialog); form = QFormLayout()
        category = QComboBox(); category.setEditable(True); category.addItems(["Listrik", "Transportasi", "Perlengkapan", "Sewa", "Lainnya"])
        description = QLineEdit(); description.setMaxLength(4000); amount = money_input()
        category.lineEdit().setMaxLength(100)
        form.addRow("Kategori", category); form.addRow("Deskripsi", description); form.addRow("Nominal", amount); root.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.Cancel | QDialogButtonBox.Save); buttons.accepted.connect(dialog.accept); buttons.rejected.connect(dialog.reject); root.addWidget(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            try: svc.create_expense(self.user, category.currentText(), description.text(), amount.value()); self.refresh_expenses()
            except Exception as exc: QMessageBox.warning(self, "Pengeluaran belum tersimpan", str(exc))

    def refresh_shifts(self):
        if "shifts" not in self.tables: return
        active = svc.current_shift(self.user.id)
        self.shift_open.setEnabled(active is None)
        self.shift_close.setEnabled(active is not None)
        if active:
            summary = svc.shift_summary(active.id)
            self.shift_status.setText(f"Aktif sejak {active.opened_at:%d/%m/%Y %H:%M}")
            self.shift_summary_label.setText(f"Modal {svc.rupiah(summary['opening'])}  ·  Penjualan {svc.rupiah(summary['sales'])}  ·  Refund {svc.rupiah(summary['refunds'])}  ·  Pengeluaran {svc.rupiah(summary['expenses'])}  ·  Kas diharapkan {svc.rupiah(summary['expected'])}")
        else:
            self.shift_status.setText("Tidak ada shift aktif")
            self.shift_summary_label.setText("Mulai shift dengan memasukkan modal awal kas.")
        with SessionLocal() as s:
            q = s.query(Shift).options(joinedload(Shift.user)).order_by(Shift.opened_at.desc())
            if self.user.role == "Kasir": q = q.filter_by(user_id=self.user.id)
            rows = q.limit(150).all()
            set_rows(self.tables["shifts"], [[x.id, x.user.name, x.opened_at.strftime("%d/%m/%Y %H:%M"), svc.rupiah(x.opening_cash), x.closed_at.strftime("%d/%m/%Y %H:%M") if x.closed_at else "Aktif", svc.rupiah(x.actual_cash) if x.actual_cash is not None else "—", svc.rupiah(x.difference) if x.difference is not None else "—"] for x in rows], (0,))

    def open_shift_action(self):
        amount, ok = QInputDialog.getInt(self, "Buka shift", "Modal awal kas (rupiah):", 0, 0, 2_000_000_000, 10000)
        if ok:
            try: svc.open_shift(self.user, amount); self.refresh_shifts()
            except Exception as exc: QMessageBox.warning(self, "Shift belum dibuka", str(exc))

    def close_shift_action(self):
        shift = svc.current_shift(self.user.id)
        if not shift: return
        summary = svc.shift_summary(shift.id)
        amount, ok = QInputDialog.getInt(self, "Tutup shift", f"Kas diharapkan {svc.rupiah(summary['expected'])}. Masukkan uang aktual:", summary["expected"], 0, 2_000_000_000, 10000)
        if not ok: return
        try:
            result = svc.close_shift(self.user, shift.id, amount)
            QMessageBox.information(self, "Shift ditutup", f"Kas diharapkan: {svc.rupiah(result['expected'])}\nKas aktual: {svc.rupiah(result['actual'])}\nSelisih: {svc.rupiah(result['difference'])}")
            self.refresh_shifts()
        except Exception as exc: QMessageBox.warning(self, "Shift belum ditutup", str(exc))

    def refresh_report(self) -> bool:
        if not hasattr(self, "report_values"):
            return False
        try:
            svc.require_role(self.user, "Owner", "Admin")
        except Exception as exc:
            QMessageBox.warning(self, "Akses ditolak", str(exc))
            return False
        start, end = self.report_start.date().toPython(), self.report_end.date().toPython()
        if end < start:
            QMessageBox.warning(self, "Rentang tanggal", "Tanggal akhir harus sama atau setelah tanggal awal.")
            return False
        try:
            current_report = svc.make_report(start, end)
            report_title = self.report_kind.currentText()
            report_headers, report_rows = self.report_detail_data(start, end, report_title, current_report)
        except Exception as exc:
            self.report_filter = None
            QMessageBox.warning(self, "Laporan gagal dimuat", str(exc))
            return False
        self.current_report = current_report
        for key, label in self.report_values.items():
            value = self.current_report.get(key, 0)
            label.setText(str(value) if key == "transactions" else svc.rupiah(value))
        self.report_period = (start, end)
        self.report_title = report_title
        self.report_headers, self.report_rows = report_headers, report_rows
        self.report_details.setColumnCount(len(self.report_headers))
        self.report_details.setHorizontalHeaderLabels(self.report_headers)
        set_rows(self.report_details, self.report_rows)
        self.report_filter = (start, end, self.report_title)
        return True

    def report_detail_data(self, start: date, end: date, kind: str, summary: dict) -> tuple[list[str], list[list[str]]]:
        if kind == "Penjualan & laba":
            headers = ["Transaksi", "Waktu", "Kasir", "Penjualan bersih", "Pajak", "Total", "Status"]
            rows = [[x.number, x.created_at.strftime("%d/%m/%Y %H:%M"), x.user.name, svc.rupiah(x.total-x.tax), svc.rupiah(x.tax), svc.rupiah(x.total), x.status] for x in summary["sales_rows"]]
        elif kind == "Produk terlaris":
            quantities, revenue = {}, {}
            for sale in summary["sales_rows"]:
                for item in sale.items:
                    quantities[item.product_name] = quantities.get(item.product_name, Decimal("0")) + Decimal(item.quantity)
                    revenue[item.product_name] = revenue.get(item.product_name, 0) + item.line_total
            headers = ["Produk", "Terjual", "Nilai baris"]
            rows = [[name, f"{quantities[name]:g}", svc.rupiah(revenue[name])] for name in sorted(quantities, key=quantities.get, reverse=True)]
        elif kind == "Stok":
            headers = ["Produk", "SKU", "Kategori", "Stok", "Satuan", "HPP rata-rata", "Nilai stok", "Status"]
            with SessionLocal() as s:
                products = s.query(Product).order_by(Product.name).all()
                rows = [[p.name, p.sku, p.category.name if p.category else "—", f"{Decimal(p.stock):g}", p.unit, svc.rupiah(p.cost), svc.rupiah(svc.round_money(Decimal(p.stock)*p.cost)), "Aktif" if p.active else "Nonaktif"] for p in products]
        elif kind == "Pergerakan stok":
            headers = ["Waktu", "Produk", "Jenis", "Perubahan", "Stok akhir", "Alasan", "Pengguna"]
            with SessionLocal() as s:
                movements = s.query(InventoryMovement).options(joinedload(InventoryMovement.product), joinedload(InventoryMovement.user)).filter(InventoryMovement.created_at >= datetime.combine(start, datetime.min.time()), InventoryMovement.created_at < datetime.combine(end+timedelta(days=1), datetime.min.time())).order_by(InventoryMovement.created_at.desc()).all()
                rows = [[m.created_at.strftime("%d/%m/%Y %H:%M"), m.product.name, m.kind, f"{Decimal(m.quantity):+g}", f"{Decimal(m.stock_after):g}", m.reason, m.user.name] for m in movements]
        elif kind == "Pembelian":
            headers = ["Nomor", "Waktu", "Pemasok", "Pencatat", "Total"]
            with SessionLocal() as s:
                purchases = s.query(Purchase).options(joinedload(Purchase.supplier), joinedload(Purchase.user)).filter(Purchase.created_at >= datetime.combine(start, datetime.min.time()), Purchase.created_at < datetime.combine(end+timedelta(days=1), datetime.min.time())).order_by(Purchase.created_at.desc()).all()
                rows = [[p.number, p.created_at.strftime("%d/%m/%Y %H:%M"), p.supplier.name if p.supplier else "—", p.user.name, svc.rupiah(p.total)] for p in purchases]
        elif kind == "Pengeluaran":
            headers = ["Nomor", "Waktu", "Kategori", "Deskripsi", "Nominal", "Pencatat"]
            rows = [[x.number, x.created_at.strftime("%d/%m/%Y %H:%M"), x.category, x.description, svc.rupiah(x.amount), x.user.name] for x in summary["expense_rows"]]
        elif kind == "Shift kasir":
            headers = ["Kasir", "Dibuka", "Ditutup", "Modal", "Diharapkan", "Aktual", "Selisih", "Status"]
            with SessionLocal() as s:
                shifts = s.query(Shift).options(joinedload(Shift.user)).filter(Shift.opened_at >= datetime.combine(start, datetime.min.time()), Shift.opened_at < datetime.combine(end+timedelta(days=1), datetime.min.time())).order_by(Shift.opened_at.desc()).all()
                rows = [[x.user.name, x.opened_at.strftime("%d/%m/%Y %H:%M"), x.closed_at.strftime("%d/%m/%Y %H:%M") if x.closed_at else "—", svc.rupiah(x.opening_cash), svc.rupiah(x.expected_cash) if x.expected_cash is not None else "—", svc.rupiah(x.actual_cash) if x.actual_cash is not None else "—", svc.rupiah(x.difference) if x.difference is not None else "—", "Aktif" if x.closed_at is None else "Ditutup"] for x in shifts]
        else:
            headers = ["Jenis", "Nomor", "Waktu", "Transaksi asal", "Nominal / alasan"]
            with SessionLocal() as s:
                refunds = s.query(Refund).options(joinedload(Refund.sale)).filter(Refund.created_at >= datetime.combine(start, datetime.min.time()), Refund.created_at < datetime.combine(end+timedelta(days=1), datetime.min.time())).order_by(Refund.created_at.desc()).all()
                voids = s.query(Sale).filter(Sale.status == "Void", Sale.voided_at >= datetime.combine(start, datetime.min.time()), Sale.voided_at < datetime.combine(end+timedelta(days=1), datetime.min.time())).order_by(Sale.voided_at.desc()).all()
                rows = [["Refund", r.number, r.created_at.strftime("%d/%m/%Y %H:%M"), r.sale.number, f"{svc.rupiah(r.amount)} · {r.reason}"] for r in refunds]
                rows.extend([["Void", x.number, x.voided_at.strftime("%d/%m/%Y %H:%M"), x.number, x.void_reason] for x in voids if x.voided_at])
        return headers, rows

    def export_report(self, kind: str):
        requested_filter = (self.report_start.date().toPython(), self.report_end.date().toPython(), self.report_kind.currentText())
        if getattr(self, "report_filter", None) != requested_filter and not self.refresh_report():
            return
        if not hasattr(self, "current_report"):
            return
        extension = "pdf" if kind == "PDF" else "xlsx"
        path, _ = QFileDialog.getSaveFileName(self, f"Ekspor {kind}", f"laporan-{date.today():%Y%m%d}.{extension}", f"{kind} (*.{extension})")
        if path:
            try:
                svc.create_report_file(path, *self.report_period, self.current_report, kind, self.report_title, self.report_headers, self.report_rows)
                QMessageBox.information(self, "Laporan diekspor", f"File tersimpan:\n{path}")
            except Exception as exc: QMessageBox.warning(self, "Ekspor gagal", str(exc))

    def refresh_users(self):
        if "users" not in self.tables: return
        try:
            svc.require_role(self.user, "Owner")
        except Exception as exc:
            QMessageBox.warning(self, "Akses ditolak", str(exc))
            set_rows(self.tables["users"], [])
            return
        with SessionLocal() as s:
            rows = s.query(User).order_by(User.name).all()
            set_rows(self.tables["users"], [[x.id, x.name, x.username, x.role, "Aktif" if x.active else "Nonaktif", x.created_at.strftime("%d/%m/%Y")] for x in rows], (0,))

    def add_user(self):
        dialog = UserDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            try: svc.create_user(self.user, dialog.name.text(), dialog.username.text(), dialog.password.text(), dialog.role.currentText(), dialog.pin.text()); self.refresh_users()
            except Exception as exc: QMessageBox.warning(self, "Pengguna belum tersimpan", str(exc))

    def toggle_user(self):
        try:
            svc.require_role(self.user, "Owner")
        except Exception as exc:
            QMessageBox.warning(self, "Akses ditolak", str(exc))
            return
        uid = selected_id(self.tables["users"])
        if not uid: return
        if uid == self.user.id:
            QMessageBox.warning(self, "Tidak dapat mengubah akun sendiri", "Akun yang sedang digunakan tidak dapat dinonaktifkan.")
            return
        with session_scope() as s:
            target = s.get(User, uid)
            if target:
                target.active = not target.active
                svc.audit(s, self.user, "Status pengguna diubah", f"{target.username}: {'aktif' if target.active else 'nonaktif'}")
        self.refresh_users()

    def load_settings(self):
        try:
            svc.require_role(self.user, "Owner")
        except Exception as exc:
            QMessageBox.warning(self, "Akses ditolak", str(exc))
            return
        with SessionLocal() as s:
            self.store_name.setText(svc.setting(s, "store_name", "Toko Saya"))
            self.store_address.setText(svc.setting(s, "store_address", ""))
            self.store_phone.setText(svc.setting(s, "store_phone", ""))
            self.receipt_note.setText(svc.setting(s, "receipt_note", ""))
            self.tax_enabled.setChecked(svc.setting(s, "tax_enabled", "false") == "true")
            self.tax_rate.setValue(float(svc.setting(s, "tax_rate", "0") or "0"))

    def save_settings(self):
        if not self.store_name.text().strip():
            QMessageBox.warning(self, "Nama toko wajib", "Isi nama toko terlebih dahulu.")
            return
        values = {"store_name": self.store_name.text().strip(), "store_address": self.store_address.text().strip(),
                  "store_phone": self.store_phone.text().strip(), "receipt_note": self.receipt_note.text().strip(),
                  "tax_enabled": "true" if self.tax_enabled.isChecked() else "false", "tax_rate": str(self.tax_rate.value())}
        try:
            svc.update_settings(values, self.user)
            QMessageBox.information(self, "Pengaturan tersimpan", "Identitas toko dan pajak berhasil diperbarui.")
        except Exception as exc:
            QMessageBox.warning(self, "Pengaturan belum tersimpan", str(exc))

    def refresh_audit(self):
        if "audit" not in self.tables: return
        try:
            svc.require_role(self.user, "Owner", "Admin")
        except Exception as exc:
            QMessageBox.warning(self, "Akses ditolak", str(exc))
            set_rows(self.tables["audit"], [])
            return
        with SessionLocal() as s:
            rows = s.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(500).all()
            set_rows(self.tables["audit"], [[x.created_at.strftime("%d/%m/%Y %H:%M:%S"), x.username, x.action, x.detail] for x in rows])

    def backup_action(self):
        try:
            svc.require_role(self.user, "Owner")
        except Exception as exc:
            QMessageBox.warning(self, "Akses ditolak", str(exc))
            return
        path, _ = QFileDialog.getSaveFileName(self, "Simpan backup database", f"kasir-backup-{datetime.now():%Y%m%d-%H%M}.db", "Database SQLite (*.db)")
        if not path: return
        try:
            backup_database(path)
            try:
                with session_scope() as s: svc.audit(s, self.user, "Backup dibuat", path)
            except Exception as exc:
                QMessageBox.warning(self, "Backup dibuat", f"File backup sudah tersimpan di:\n{path}\n\nCatatan audit tidak dapat disimpan: {exc}")
                return
            QMessageBox.information(self, "Backup berhasil", f"Salinan database tersimpan di:\n{path}")
        except Exception as exc: QMessageBox.warning(self, "Backup gagal", str(exc))

    def restore_action(self):
        try:
            svc.require_role(self.user, "Owner")
        except Exception as exc:
            QMessageBox.warning(self, "Akses ditolak", str(exc))
            return
        path, _ = QFileDialog.getOpenFileName(self, "Pilih backup Kasir Desktop", "", "Database SQLite (*.db *.sqlite)")
        if not path: return
        if QMessageBox.question(self, "Konfirmasi restore", "Database aktif akan diganti. Backup otomatis database saat ini akan dibuat terlebih dahulu. Lanjutkan?") != QMessageBox.StandardButton.Yes:
            return
        try:
            safety = DATABASE_PATH.with_name(f"kasir-sebelum-restore-{datetime.now():%Y%m%d-%H%M%S-%f}.db")
            backup_database(safety)
            restore_database(path)
        except Exception as exc:
            safety_note = f"\n\nBackup otomatis: {safety}" if "safety" in locals() and safety.exists() else ""
            QMessageBox.warning(self, "Restore gagal", f"Database aktif tidak diganti.\n\n{exc}{safety_note}")
            return
        audit_note = ""
        try:
            with session_scope() as s:
                restored_actor = s.query(User).filter_by(username=self.user.username).first()
                svc.audit(s, restored_actor, "Database dipulihkan", f"Sumber {path} · salinan sebelum restore {safety}")
        except Exception as exc:
            audit_note = f"\n\nCatatan audit pemulihan tidak tersimpan: {exc}"
        QMessageBox.information(self, "Restore selesai", f"Database telah dipulihkan. Aplikasi akan ditutup agar Anda dapat masuk kembali dengan akun dari backup.\n\nSalinan sebelum restore:\n{safety}{audit_note}")
        QApplication.instance().quit()

    def do_logout(self):
        svc.logout(self.user)
        self.hide()
        login = LoginDialog()
        if login.exec() == QDialog.DialogCode.Accepted and login.user:
            window = MainWindow(login.user)
            QApplication.instance().main_window = window
            window.show()
            self.close()
        else:
            QApplication.instance().quit()


APP_STYLE = """
QWidget { font-family: 'Segoe UI'; font-size: 10pt; color: #0A0A0A; }
QMainWindow, #shell { background: #FAFAFA; }
#sidebar { background: #FFFFFF; border-right: 1px solid #E8E8EC; }
#brand { color: #0A0A0A; font-size: 13pt; font-weight: 700; }
#sidebarMeta { color: #6B6B6B; font-size: 9pt; }
#navScroll, #navScroll QWidget { background: transparent; }
#navGroupTitle { color: #6B6B6B; font-size: 8pt; font-weight: 700; padding: 5px 10px 3px; }
#sidebar QPushButton#navButton { text-align: left; border: 1px solid transparent; border-radius: 6px; padding: 8px 10px; color: #45454B; background: transparent; font-weight: 400; }
#sidebar QPushButton#navButton:hover { background: #F3F3F6; color: #0A0A0A; }
#sidebar QPushButton#navButton:checked { background: #EEEEFF; color: #4F46E5; font-weight: 700; }
#sidebar QPushButton#navButton:focus { border: 2px solid #6366F1; }
#sidebar #userChip { background: #F3F3F6; border: 1px solid #E8E8EC; border-radius: 8px; padding: 10px; color: #0A0A0A; font-weight: 700; }
#sidebar #logoutButton { text-align: left; background: transparent; color: #6B6B6B; border-color: transparent; }
#sidebar #logoutButton:hover { background: #F3F3F6; color: #0A0A0A; }
#muted { color: #6B6B6B; }
#pageTitle { font-size: 22pt; font-weight: 700; color: #0A0A0A; }
#sectionTitle { font-size: 12pt; font-weight: 700; color: #0A0A0A; }
#metric { font-size: 22pt; font-weight: 700; color: #0A0A0A; }
#metricSmall { font-size: 16pt; font-weight: 700; color: #0A0A0A; }
#panel { background: #FFFFFF; border: 1px solid #E8E8EC; border-radius: 12px; }
#statusPill { color: #45454B; background: #F3F3F6; border: 1px solid #E8E8EC; border-radius: 6px; padding: 5px 9px; font-weight: 400; }
#hint { background: #F1F1FF; border: 1px solid #E3E3FF; border-radius: 8px; color: #45454B; padding: 10px 12px; }
#error { color: #B42318; min-height: 20px; }
QPushButton { background: #FFFFFF; border: 1px solid #D6D6DC; border-radius: 6px; padding: 8px 13px; font-weight: 700; }
QPushButton:hover { background: #F3F3F6; border-color: #B9BAC4; }
QPushButton:pressed { background: #E8E8EC; }
QPushButton:disabled { background: #F3F3F6; color: #6B6B6B; border-color: #E8E8EC; }
QPushButton[primary="true"] { background: #5E5FE7; color: #FFFFFF; border-color: #5E5FE7; }
QPushButton[primary="true"]:hover { background: #4F46E5; border-color: #4F46E5; }
QPushButton[primary="true"]:disabled { background: #A5A6F2; border-color: #A5A6F2; }
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit, QTextEdit { background: #FFFFFF; border: 1px solid #D6D6DC; border-radius: 6px; padding: 7px 9px; selection-background-color: #DCDDFB; selection-color: #0A0A0A; }
QLineEdit:hover, QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover, QDateEdit:hover, QTextEdit:hover { border-color: #B9BAC4; }
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QDateEdit:focus, QTextEdit:focus { border: 2px solid #6366F1; }
QTableWidget { background: #FFFFFF; border: 1px solid #E8E8EC; border-radius: 8px; gridline-color: transparent; alternate-background-color: #FAFAFC; selection-background-color: #EEEEFF; selection-color: #0A0A0A; outline: 0; }
QTableWidget:focus { border: 2px solid #6366F1; }
QHeaderView::section { background: #F3F3F6; color: #45454B; padding: 9px 8px; border: none; border-bottom: 1px solid #E8E8EC; font-weight: 700; }
QTableWidget::item { padding: 6px; border-bottom: 1px solid #F0F0F3; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: #C9C9D1; border-radius: 4px; min-height: 24px; }
QScrollBar::handle:vertical:hover { background: #9C9CA8; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical, QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { height: 0; background: transparent; }
QDialog { background: #FAFAFA; }
QToolTip { color: #FFFFFF; background: #29292F; border: 1px solid #29292F; padding: 5px 7px; }
"""

