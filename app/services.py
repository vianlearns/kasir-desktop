from __future__ import annotations

from datetime import datetime, date, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import time as monotonic_time

from sqlalchemy import func
from sqlalchemy.orm import joinedload

from .database import SessionLocal, session_scope
from .models import (
    AuditLog, Category, Expense, InventoryMovement, Product, Purchase,
    PurchaseItem, Refund, RefundItem, Sale, SaleItem, Setting, Shift,
    Supplier, User,
)
from .security import hash_password, verify_password
from .validation import ProductInput, SupplierInput, validate_input

_login_failures: dict[str, tuple[int, float]] = {}
_pin_failures: dict[int, tuple[int, float]] = {}


def rupiah(amount: int | None) -> str:
    value = int(amount or 0)
    return "Rp " + f"{value:,}".replace(",", ".")


def qty(value: object) -> Decimal:
    try:
        return Decimal(str(value)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    except Exception:
        raise ValueError("Kuantitas harus berupa angka yang valid.")


def money(value: object) -> int:
    try:
        return int(Decimal(str(value)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    except Exception:
        raise ValueError("Nominal harus berupa angka yang valid.")


def audit(session, user: User | None, action: str, detail: str = "") -> None:
    session.add(AuditLog(user_id=user.id if user else None, username=user.username if user else "sistem", action=action, detail=detail))


def require_role(user: User, *roles: str) -> None:
    if user.role not in roles:
        raise PermissionError("Akun ini tidak memiliki hak untuk melakukan tindakan tersebut.")


def setting(session, key: str, default: str = "") -> str:
    item = session.get(Setting, key)
    return item.value if item else default


def set_setting(key: str, value: str, user: User) -> None:
    require_role(user, "Owner")
    with session_scope() as s:
        item = s.get(Setting, key)
        if item is None:
            s.add(Setting(key=key, value=value))
        else:
            item.value = value
        audit(s, user, "Pengaturan toko diubah", key)


def has_users() -> bool:
    with SessionLocal() as s:
        return s.query(User.id).first() is not None


def create_owner(name: str, username: str, password: str) -> User:
    name, username = name.strip(), username.strip().lower()
    if len(name) < 2 or len(username) < 3 or len(password) < 8:
        raise ValueError("Isi nama, username minimal 3 karakter, dan password minimal 8 karakter.")
    with session_scope() as s:
        if s.query(User).filter(func.lower(User.username) == username).first():
            raise ValueError("Username sudah digunakan.")
        user = User(name=name, username=username, password_hash=hash_password(password), role="Owner", active=True)
        s.add(user)
        s.flush()
        audit(s, user, "Akun Owner dibuat", "Pengaturan awal aplikasi")
        return user


def create_user(actor: User, name: str, username: str, password: str, role: str, pin: str = "") -> None:
    if actor.role != "Owner":
        raise PermissionError("Hanya Owner yang dapat mengelola pengguna.")
    name, username = name.strip(), username.strip().lower()
    if role not in ("Admin", "Kasir") or len(name) < 2 or len(username) < 3 or len(password) < 8:
        raise ValueError("Isi data dengan benar. Password minimal 8 karakter.")
    if role == "Kasir" and (not pin.isdigit() or not 4 <= len(pin) <= 6):
        raise ValueError("PIN kasir wajib berisi 4–6 angka.")
    with session_scope() as s:
        if s.query(User).filter(func.lower(User.username) == username).first():
            raise ValueError("Username sudah digunakan.")
        s.add(User(name=name, username=username, password_hash=hash_password(password), pin_hash=hash_password(pin) if role == "Kasir" else None, role=role, active=True))
        audit(s, actor, "Pengguna dibuat", f"{name} · {role}")


def verify_cashier_pin(user: User, pin: str) -> bool:
    if user.role != "Kasir" or not user.pin_hash:
        return False
    attempts, blocked_until = _pin_failures.get(user.id, (0, 0.0))
    if monotonic_time.monotonic() < blocked_until:
        return False
    if verify_password(user.pin_hash, pin):
        _pin_failures.pop(user.id, None)
        return True
    attempts += 1
    _pin_failures[user.id] = (0, monotonic_time.monotonic() + 60) if attempts >= 5 else (attempts, 0.0)
    return False


def login(username: str, password: str) -> User | None:
    key = username.strip().lower()
    attempts, blocked_until = _login_failures.get(key, (0, 0.0))
    if monotonic_time.monotonic() < blocked_until:
        return None
    with session_scope() as s:
        user = s.query(User).filter(func.lower(User.username) == key).first()
        if not user or not user.active or not verify_password(user.password_hash, password):
            audit(s, None, "Login gagal", "Kredensial tidak valid")
            attempts += 1
            _login_failures[key] = (0, monotonic_time.monotonic() + 60) if attempts >= 5 else (attempts, 0.0)
            return None
        _login_failures.pop(key, None)
        audit(s, user, "Login", "Berhasil")
        s.expunge(user)
        return user


def logout(user: User) -> None:
    with session_scope() as s:
        audit(s, user, "Logout", "Berhasil")


def current_shift(user_id: int) -> Shift | None:
    with SessionLocal() as s:
        item = s.query(Shift).filter_by(user_id=user_id, closed_at=None).order_by(Shift.id.desc()).first()
        if item:
            s.expunge(item)
        return item


def create_product(user: User, values: dict, product_id: int | None = None) -> None:
    require_role(user, "Owner", "Admin")
    values = validate_input(ProductInput, values).model_dump()
    with session_scope() as s:
        name, sku = values["name"].strip(), values["sku"].strip().upper()
        if not name or not sku:
            raise ValueError("Nama dan SKU produk wajib diisi.")
        duplicate = s.query(Product).filter(func.upper(Product.sku) == sku)
        if product_id:
            duplicate = duplicate.filter(Product.id != product_id)
        if duplicate.first():
            raise ValueError("SKU sudah digunakan produk lain.")
        category_id = values.get("category_id")
        product = s.get(Product, product_id) if product_id else Product()
        if product is None:
            raise ValueError("Produk tidak ditemukan.")
        previous = f"{product.name} ({product.sku})" if product_id else ""
        product.name, product.sku = name, sku
        product.barcode = values.get("barcode", "").strip()
        product.category_id = category_id
        product.unit = values.get("unit", "pcs")
        product.price = money(values.get("price", 0))
        product.cost = money(values.get("cost", 0))
        product.active = bool(values.get("active", True))
        if not product_id:
            product.stock = Decimal("0")
            s.add(product)
        s.flush()
        audit(s, user, "Produk diubah" if product_id else "Produk dibuat", previous or f"{name} · SKU {sku}")


def adjust_stock(user: User, product_id: int, new_stock: Decimal, reason: str) -> None:
    require_role(user, "Owner", "Admin")
    new_stock, reason = qty(new_stock), reason.strip()
    if not reason:
        raise ValueError("Alasan penyesuaian stok wajib diisi.")
    with session_scope() as s:
        product = s.get(Product, product_id)
        if not product:
            raise ValueError("Produk tidak ditemukan.")
        delta = new_stock - Decimal(product.stock)
        if not delta:
            raise ValueError("Jumlah stok tidak berubah.")
        if new_stock < 0:
            raise ValueError("Stok tidak boleh negatif.")
        product.stock = new_stock
        s.add(InventoryMovement(product_id=product.id, kind="Penyesuaian", quantity=delta, stock_after=new_stock, reason=reason, user_id=user.id))
        audit(s, user, "Stok disesuaikan", f"{product.name}: {delta:+} {product.unit}; {reason}")


def add_stock_at_cost(product: Product, amount: Decimal, unit_cost: int) -> None:
    old_stock = Decimal(product.stock)
    amount = Decimal(amount)
    new_stock = old_stock + amount
    if new_stock > 0:
        product.cost = int(((old_stock * Decimal(product.cost) + amount * Decimal(unit_cost)) / new_stock).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    product.stock = new_stock


def create_supplier(user: User, values: dict, supplier_id: int | None = None) -> None:
    require_role(user, "Owner", "Admin")
    values = validate_input(SupplierInput, values).model_dump()
    with session_scope() as s:
        item = s.get(Supplier, supplier_id) if supplier_id else Supplier()
        if not item:
            raise ValueError("Pemasok tidak ditemukan.")
        if not values.get("name", "").strip():
            raise ValueError("Nama pemasok wajib diisi.")
        item.name = values["name"].strip()
        item.phone = values.get("phone", "").strip()
        item.address = values.get("address", "").strip()
        item.notes = values.get("notes", "").strip()
        item.active = bool(values.get("active", True))
        if not supplier_id:
            s.add(item)
        audit(s, user, "Pemasok diubah" if supplier_id else "Pemasok dibuat", item.name)


def create_category(user: User, name: str) -> None:
    require_role(user, "Owner", "Admin")
    name = name.strip()
    if not name:
        raise ValueError("Nama kategori wajib diisi.")
    with session_scope() as s:
        if s.query(Category).filter(func.lower(Category.name) == name.lower()).first():
            raise ValueError("Kategori tersebut sudah ada.")
        s.add(Category(name=name))
        audit(s, user, "Kategori dibuat", name)


def checkout(user: User, cart: list[dict], paid: int, transaction_discount: int = 0) -> tuple[Sale, dict]:
    if not cart:
        raise ValueError("Keranjang masih kosong.")
    with session_scope() as s:
        shift = s.query(Shift).filter_by(user_id=user.id, closed_at=None).first()
        if user.role == "Kasir" and not shift:
            raise ValueError("Buka shift kasir sebelum memproses penjualan.")
        snapshots = []
        subtotal = 0
        item_discount = 0
        requested_by_product: dict[int, Decimal] = {}
        for row in cart:
            product = s.get(Product, int(row["product_id"]))
            amount = qty(row["quantity"])
            if not product or not product.active:
                raise ValueError("Salah satu produk sudah tidak aktif.")
            requested = requested_by_product.get(product.id, Decimal("0")) + amount
            if amount <= 0 or Decimal(product.stock) < requested:
                raise ValueError(f"Stok {product.name} tidak mencukupi.")
            requested_by_product[product.id] = requested
            line = int((Decimal(product.price) * amount).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            discount = max(0, min(line, money(row.get("discount", 0))))
            subtotal += line
            item_discount += discount
            snapshots.append((product, amount, line, discount))
        transaction_discount = max(0, money(transaction_discount))
        base_before_transaction_discount = subtotal - item_discount
        if transaction_discount > base_before_transaction_discount:
            raise ValueError("Diskon transaksi melebihi nilai belanja setelah diskon produk.")
        taxable = base_before_transaction_discount - transaction_discount
        tax_enabled = setting(s, "tax_enabled", "false") == "true"
        rate = Decimal(setting(s, "tax_rate", "0") or "0") if tax_enabled else Decimal("0")
        tax = int((Decimal(taxable) * rate / Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        total = taxable + tax
        paid = money(paid)
        if paid < total:
            raise ValueError("Uang diterima kurang dari total pembayaran.")
        number = "TRX-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        sale = Sale(number=number, user_id=user.id, shift_id=shift.id if shift else None,
                    subtotal=subtotal, item_discount=item_discount,
                    transaction_discount=transaction_discount, tax_rate=str(rate), tax=tax,
                    total=total, paid=paid, change=paid-total)
        s.add(sale)
        s.flush()
        for product, amount, line, discount in snapshots:
            net = line - discount
            sale.items.append(SaleItem(product_id=product.id, product_name=product.name, sku=product.sku,
                                       quantity=amount, unit_price=product.price, unit_cost=product.cost,
                                       discount=discount, line_total=net))
            product.stock = Decimal(product.stock) - amount
            s.add(InventoryMovement(product_id=product.id, kind="Penjualan", quantity=-amount,
                                    stock_after=product.stock, reason=f"Transaksi {number}",
                                    user_id=user.id, reference=number))
        audit(s, user, "Penjualan disimpan", f"{number} · {rupiah(total)}")
        s.flush()
        return sale, {"subtotal": subtotal, "item_discount": item_discount,
                      "transaction_discount": transaction_discount, "tax": tax,
                      "tax_rate": rate, "total": total, "paid": paid, "change": paid-total}


def create_purchase(user: User, supplier_id: int | None, rows: list[dict]) -> Purchase:
    require_role(user, "Owner", "Admin")
    if not rows:
        raise ValueError("Tambahkan minimal satu produk ke pembelian.")
    with session_scope() as s:
        number = "BL-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        purchase = Purchase(number=number, supplier_id=supplier_id, user_id=user.id, total=0)
        s.add(purchase)
        s.flush()
        total = 0
        for row in rows:
            product = s.get(Product, int(row["product_id"]))
            amount, unit_cost = qty(row["quantity"]), money(row["unit_cost"])
            if not product or not product.active or amount <= 0 or unit_cost < 0:
                raise ValueError("Periksa produk, kuantitas, dan harga beli.")
            old_stock = Decimal(product.stock)
            new_stock = old_stock + amount
            if new_stock > 0:
                product.cost = int(((old_stock * Decimal(product.cost) + amount * Decimal(unit_cost)) / new_stock).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            product.stock = new_stock
            line = int((amount * Decimal(unit_cost)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            total += line
            purchase.items.append(PurchaseItem(product_id=product.id, product_name=product.name, quantity=amount, unit_cost=unit_cost, line_total=line))
            s.add(InventoryMovement(product_id=product.id, kind="Pembelian", quantity=amount,
                                    stock_after=new_stock, reason=f"Pembelian {number}", user_id=user.id, reference=number))
        purchase.total = total
        audit(s, user, "Pembelian dicatat", f"{number} · {rupiah(total)}")
        return purchase


def create_expense(user: User, category: str, description: str, amount: int) -> None:
    require_role(user, "Owner", "Admin")
    amount = money(amount)
    if amount <= 0 or not category.strip() or not description.strip():
        raise ValueError("Kategori, deskripsi, dan nominal pengeluaran wajib diisi.")
    with session_scope() as s:
        shift = s.query(Shift).filter_by(user_id=user.id, closed_at=None).first()
        number = "EXP-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        s.add(Expense(number=number, category=category.strip(), description=description.strip(), amount=amount, user_id=user.id, shift_id=shift.id if shift else None))
        audit(s, user, "Pengeluaran dicatat", f"{number} · {rupiah(amount)}")


def open_shift(user: User, opening_cash: int) -> Shift:
    opening_cash = money(opening_cash)
    if opening_cash < 0:
        raise ValueError("Modal awal tidak boleh negatif.")
    with session_scope() as s:
        if s.query(Shift).filter_by(user_id=user.id, closed_at=None).first():
            raise ValueError("Masih ada shift aktif. Tutup shift tersebut terlebih dahulu.")
        shift = Shift(user_id=user.id, opening_cash=opening_cash)
        s.add(shift)
        s.flush()
        audit(s, user, "Shift dibuka", f"Modal awal {rupiah(opening_cash)}")
        return shift


def shift_summary(shift_id: int) -> dict:
    with SessionLocal() as s:
        shift = s.get(Shift, shift_id)
        if not shift:
            raise ValueError("Shift tidak ditemukan.")
        sales = s.query(func.coalesce(func.sum(Sale.total), 0)).filter_by(shift_id=shift_id, status="Selesai").scalar() or 0
        refunds = s.query(func.coalesce(func.sum(Refund.amount), 0)).filter_by(shift_id=shift_id).scalar() or 0
        expenses = s.query(func.coalesce(func.sum(Expense.amount), 0)).filter_by(shift_id=shift_id).scalar() or 0
        expected = shift.opening_cash + int(sales) - int(refunds) - int(expenses)
        return {"opening": shift.opening_cash, "sales": int(sales), "refunds": int(refunds), "expenses": int(expenses), "expected": expected, "closed_at": shift.closed_at}


def close_shift(user: User, shift_id: int, actual: int) -> dict:
    actual = money(actual)
    with session_scope() as s:
        shift = s.get(Shift, shift_id)
        if not shift or shift.closed_at:
            raise ValueError("Shift sudah ditutup atau tidak ditemukan.")
        if user.role == "Kasir" and shift.user_id != user.id:
            raise PermissionError("Kasir hanya dapat menutup shift sendiri.")
        sales = s.query(func.coalesce(func.sum(Sale.total), 0)).filter_by(shift_id=shift_id, status="Selesai").scalar() or 0
        refunds = s.query(func.coalesce(func.sum(Refund.amount), 0)).filter_by(shift_id=shift_id).scalar() or 0
        expenses = s.query(func.coalesce(func.sum(Expense.amount), 0)).filter_by(shift_id=shift_id).scalar() or 0
        expected = shift.opening_cash + int(sales) - int(refunds) - int(expenses)
        shift.closed_at, shift.actual_cash, shift.expected_cash, shift.difference = datetime.now(), actual, expected, actual-expected
        audit(s, user, "Shift ditutup", f"Kas diharapkan {rupiah(expected)} · aktual {rupiah(actual)} · selisih {rupiah(actual-expected)}")
        return {"opening": shift.opening_cash, "sales": int(sales), "refunds": int(refunds), "expenses": int(expenses), "expected": expected, "actual": actual, "difference": actual-expected}


def refund_items(user: User, sale_id: int, rows: list[dict], reason: str) -> Refund:
    require_role(user, "Owner", "Admin")
    if not reason.strip() or not rows:
        raise ValueError("Alasan refund dan produk yang direfund wajib diisi.")
    with session_scope() as s:
        sale = s.query(Sale).options(joinedload(Sale.items)).filter_by(id=sale_id).first()
        if not sale or sale.status != "Selesai":
            raise ValueError("Transaksi tidak tersedia untuk refund.")
        refunded_by_item = {}
        for ri in s.query(RefundItem).join(Refund).filter(Refund.sale_id == sale_id).all():
            refunded_by_item[ri.sale_item_id] = refunded_by_item.get(ri.sale_item_id, Decimal("0")) + Decimal(ri.quantity)
        refund_rows = []
        total_refund = 0
        net_basis = sum(x.line_total for x in sale.items)
        for row in rows:
            item = next((i for i in sale.items if i.id == int(row["sale_item_id"])), None)
            if not item:
                raise ValueError("Item transaksi tidak ditemukan.")
            amount = qty(row["quantity"])
            remaining = Decimal(item.quantity) - refunded_by_item.get(item.id, Decimal("0"))
            if amount <= 0 or amount > remaining:
                raise ValueError(f"Kuantitas refund {item.product_name} melebihi sisa barang.")
            base_value = Decimal(item.line_total) * amount / Decimal(item.quantity)
            allocated = int((base_value * Decimal(sale.total) / Decimal(net_basis or 1)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
            total_refund += allocated
            refund_rows.append((item, amount, allocated, bool(row.get("restock", False))))
            refunded_by_item[item.id] = refunded_by_item.get(item.id, Decimal("0")) + amount
        already = s.query(func.coalesce(func.sum(Refund.amount), 0)).filter_by(sale_id=sale_id).scalar() or 0
        if total_refund <= 0 or already + total_refund > sale.total:
            raise ValueError("Nilai refund melebihi nilai transaksi yang masih dapat dikembalikan.")
        number = "RFD-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        shift = s.query(Shift).filter_by(user_id=user.id, closed_at=None).first()
        if not shift:
            raise ValueError("Buka shift sebelum mengembalikan uang tunai untuk refund.")
        refund = Refund(number=number, sale_id=sale.id, amount=total_refund, reason=reason.strip(), requested_by=user.id, approved_by=user.id, shift_id=shift.id if shift else None)
        s.add(refund)
        s.flush()
        for item, amount, value, restock in refund_rows:
            refund.items.append(RefundItem(sale_item_id=item.id, quantity=amount, amount=value, restock=restock))
            if restock and item.product_id:
                product = s.get(Product, item.product_id)
                add_stock_at_cost(product, amount, item.unit_cost)
                s.add(InventoryMovement(product_id=product.id, kind="Refund", quantity=amount, stock_after=product.stock,
                                        reason=f"Refund {number} · barang layak jual", user_id=user.id, reference=number))
            elif item.product_id:
                product = s.get(Product, item.product_id)
                s.add(InventoryMovement(product_id=product.id, kind="Refund tidak layak", quantity=Decimal("0"), stock_after=product.stock,
                                        reason=f"Refund {number} · barang tidak layak jual", user_id=user.id, reference=number))
        audit(s, user, "Refund disetujui", f"{number} · transaksi {sale.number} · {rupiah(total_refund)}")
        return refund


def void_sale(user: User, sale_id: int, reason: str) -> None:
    require_role(user, "Owner", "Admin")
    if not reason.strip():
        raise ValueError("Alasan pembatalan wajib diisi.")
    with session_scope() as s:
        sale = s.query(Sale).options(joinedload(Sale.items)).filter_by(id=sale_id).first()
        if not sale or sale.status != "Selesai":
            raise ValueError("Transaksi sudah dibatalkan atau tidak ditemukan.")
        if s.query(Refund.id).filter_by(sale_id=sale_id).first():
            raise ValueError("Transaksi yang sudah memiliki refund tidak dapat di-void.")
        sale.status, sale.void_reason = "Void", reason.strip()
        for item in sale.items:
            if not item.product_id:
                continue
            product = s.get(Product, item.product_id)
            add_stock_at_cost(product, Decimal(item.quantity), item.unit_cost)
            s.add(InventoryMovement(product_id=product.id, kind="Void", quantity=item.quantity, stock_after=product.stock,
                                    reason=f"Pembalikan {sale.number}: {reason.strip()}", user_id=user.id, reference=sale.number))
        audit(s, user, "Transaksi di-void", f"{sale.number} · {reason.strip()}")


def sales_between(start: date, end: date, include_void: bool = True) -> list[Sale]:
    with SessionLocal() as s:
        q = s.query(Sale).options(joinedload(Sale.user)).filter(Sale.created_at >= datetime.combine(start, time.min), Sale.created_at < datetime.combine(end + timedelta(days=1), time.min))
        if not include_void:
            q = q.filter(Sale.status == "Selesai")
        rows = q.order_by(Sale.created_at.desc()).all()
        for row in rows:
            s.expunge(row)
        return rows


def make_report(start: date, end: date) -> dict:
    with SessionLocal() as s:
        period = (Sale.created_at >= datetime.combine(start, time.min), Sale.created_at < datetime.combine(end + timedelta(days=1), time.min))
        sales = s.query(Sale).options(joinedload(Sale.items), joinedload(Sale.user)).filter(*period, Sale.status == "Selesai").all()
        refunds = s.query(Refund).join(Sale).filter(*period).all()
        expenses = s.query(Expense).options(joinedload(Expense.user)).filter(Expense.created_at >= datetime.combine(start, time.min), Expense.created_at < datetime.combine(end + timedelta(days=1), time.min)).all()
        # Exclude collected tax from business revenue; refund tax is excluded proportionally.
        gross_sales = sum(x.total - x.tax for x in sales)
        refund_amount = sum(int((Decimal(x.amount) * Decimal((x.sale.total - x.sale.tax) if x.sale else 0) / Decimal((x.sale.total if x.sale else 0) or 1)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)) for x in refunds)
        cogs = sum(int(Decimal(i.quantity) * Decimal(i.unit_cost)) for sale in sales for i in sale.items)
        refunded_cogs = 0
        for refund in refunds:
            for item in refund.items:
                original = s.get(SaleItem, item.sale_item_id)
                if original and item.restock:
                    refunded_cogs += int(Decimal(item.quantity) * Decimal(original.unit_cost))
        expense_amount = sum(x.amount for x in expenses)
        return {"sales": gross_sales, "refunds": refund_amount, "net_sales": gross_sales-refund_amount,
                "cogs": cogs-refunded_cogs, "gross_cogs": cogs, "refunded_cogs": refunded_cogs,
                "gross_profit": gross_sales-refund_amount-(cogs-refunded_cogs),
                "expenses": expense_amount, "net_profit": gross_sales-refund_amount-(cogs-refunded_cogs)-expense_amount,
                "transactions": len(sales), "expense_rows": expenses, "sales_rows": sales}


def create_report_file(path: str | Path, start: date, end: date, data: dict, kind: str,
                       report_title: str = "Penjualan & laba", detail_headers: list[str] | None = None,
                       detail_rows: list[list[str]] | None = None) -> None:
    path = Path(path)
    if kind == "Excel":
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
        from openpyxl.utils import get_column_letter
        book = Workbook()
        sheet = book.active
        sheet.title = "Ringkasan"
        sheet.append(["Laporan Kasir Desktop", f"{start:%d/%m/%Y} – {end:%d/%m/%Y}"])
        sheet.append(["Waktu dibuat", datetime.now().strftime("%d/%m/%Y %H:%M")])
        sheet.append([])
        for label, value in [("Penjualan", data["sales"]), ("Refund pendapatan", data["refunds"]), ("Penjualan bersih", data["net_sales"]), ("HPP bersih", data["cogs"]), ("Laba kotor", data["gross_profit"]), ("Pengeluaran", data["expenses"]), ("Laba bersih", data["net_profit"]), ("Jumlah transaksi", data["transactions"])]:
            sheet.append([label, value])
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="17324D")
        sheet.column_dimensions["A"].width = 26
        sheet.column_dimensions["B"].width = 30
        detail = book.create_sheet("Rincian")
        detail.append([report_title])
        detail.append(detail_headers or ["Informasi"])
        for row in detail_rows or []:
            detail.append(row)
        for col in detail[2]:
            col.font = Font(bold=True, color="FFFFFF")
            col.fill = PatternFill("solid", fgColor="17324D")
        detail.freeze_panes = "A3"
        last_column = get_column_letter(detail.max_column)
        detail.auto_filter.ref = f"A2:{last_column}{detail.max_row}"
        for col in detail.columns:
            letter = col[0].column_letter
            detail.column_dimensions[letter].width = min(38, max(14, max(len(str(cell.value or "")) for cell in col)+2))
        book.save(path)
    else:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
        styles = getSampleStyleSheet()
        doc = SimpleDocTemplate(str(path), pagesize=A4)
        rows = [["Metrik", "Nilai"]]
        for label, value in [("Penjualan", data["sales"]), ("Refund pendapatan", data["refunds"]), ("Penjualan bersih", data["net_sales"]), ("HPP bersih", data["cogs"]), ("Laba kotor", data["gross_profit"]), ("Pengeluaran", data["expenses"]), ("Laba bersih", data["net_profit"]), ("Jumlah transaksi", data["transactions"])]:
            rows.append([label, rupiah(value) if label != "Jumlah transaksi" else str(value)])
        table = Table(rows, colWidths=[240, 220])
        table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17324d")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("GRID", (0, 0), (-1, -1), .4, colors.HexColor("#d8e0e8")), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f7fa")]), ("PADDING", (0, 0), (-1, -1), 9)]))
        story = [Paragraph("Laporan Usaha", styles["Title"]), Paragraph(f"Periode {start:%d/%m/%Y} – {end:%d/%m/%Y}", styles["Normal"]), Paragraph(f"Dibuat {datetime.now():%d/%m/%Y %H:%M}", styles["Normal"]), Spacer(1, 20), table]
        detail = [detail_headers or ["Informasi"]]
        detail.extend(detail_rows or [])
        if detail_rows:
            story.extend([PageBreak(), Paragraph("Rincian transaksi", styles["Heading2"]), Spacer(1, 8)])
            story[-2] = Paragraph(report_title, styles["Heading2"])
            ncols = max(1, len(detail[0]))
            detail_table = Table(detail, repeatRows=1, colWidths=[460/ncols]*ncols)
            detail_table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17324d")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("GRID", (0, 0), (-1, -1), .35, colors.HexColor("#cbd5df")), ("FONTSIZE", (0, 0), (-1, -1), 7), ("PADDING", (0, 0), (-1, -1), 5)]))
            story.append(detail_table)
        doc.build(story)


def create_receipt_pdf(path: str | Path, sale_id: int) -> None:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib import colors
    with SessionLocal() as s:
        sale = s.query(Sale).options(joinedload(Sale.items), joinedload(Sale.user)).filter_by(id=sale_id).first()
        if not sale:
            raise ValueError("Transaksi tidak ditemukan.")
        store = setting(s, "store_name", "Toko Saya")
        address, phone = setting(s, "store_address", ""), setting(s, "store_phone", "")
        note = setting(s, "receipt_note", "Terima kasih telah berbelanja")
        rows = [["Produk", "Qty", "Harga", "Jumlah"]]
        for item in sale.items:
            rows.append([item.product_name, f"{Decimal(item.quantity):.3f}".rstrip("0").rstrip("."), rupiah(item.unit_price), rupiah(item.line_total)])
        rows.extend([["Subtotal", "", "", rupiah(sale.subtotal)], ["Diskon", "", "", rupiah(sale.item_discount+sale.transaction_discount)], ["Pajak", "", "", rupiah(sale.tax)], ["TOTAL", "", "", rupiah(sale.total)], ["Tunai", "", "", rupiah(sale.paid)], ["Kembalian", "", "", rupiah(sale.change)]])
        table = Table(rows, colWidths=[220, 55, 100, 100])
        table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17324d")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("GRID", (0, 0), (-1, -1), .35, colors.HexColor("#cbd5df")), ("ALIGN", (1, 0), (-1, -1), "RIGHT"), ("PADDING", (0, 0), (-1, -1), 7)]))
        story = [Paragraph(store, getSampleStyleSheet()["Title"]), Paragraph(address, getSampleStyleSheet()["Normal"]), Paragraph(phone, getSampleStyleSheet()["Normal"]), Spacer(1, 12), Paragraph(f"{sale.number} · {sale.created_at:%d/%m/%Y %H:%M}", getSampleStyleSheet()["Normal"]), Paragraph(f"Kasir: {sale.user.name}", getSampleStyleSheet()["Normal"]), Spacer(1, 12), table, Spacer(1, 18), Paragraph(note, getSampleStyleSheet()["Normal"])]
        SimpleDocTemplate(str(path), pagesize=A4).build(story)

