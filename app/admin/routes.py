
from flask import render_template, redirect, url_for, flash, abort
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from app.admin import admin_bp
from app.admin.forms import RoomForm, CategoryForm, ItemForm, AssetForm, StaffForm
from app.models import Room, User, Asset, Category, Item, InventoryRequest
from app.auth.permissions import role_required
from app.extensions import db


# ==================================================
# ADMIN DASHBOARD
# ==================================================

@admin_bp.route("/dashboard")
@role_required("admin")
def dashboard():
    return render_template("admin/dashboard.html")


# ==================================================
# MANAJEMEN PERMINTAAN - READ
# ==================================================

@admin_bp.route("/requests")
@role_required("admin")
def requests():

    stmt = (
        select(InventoryRequest)
        .options(
            selectinload(InventoryRequest.requester),
            selectinload(InventoryRequest.requester_room)
        )
        .order_by(
            InventoryRequest.requested_at.desc()
        )
    )

    requests_data = db.session.scalars(stmt).all()

    return render_template(
        "admin/requests/index.html",
        requests=requests_data
    )


# ==================================================
# MANAJEMEN RUANGAN - READ
# ==================================================

@admin_bp.route("/rooms")
@role_required("admin")
def rooms():

    stmt = (
        select(Room)
        .order_by(
            Room.room_type.asc(),
            Room.room_name.asc()
        )
    )

    rooms_data = db.session.scalars(stmt).all()

    return render_template(
        "admin/rooms/index.html",
        rooms=rooms_data
    )


# ==================================================
# MANAJEMEN RUANGAN - CREATE
# ==================================================

@admin_bp.route("/rooms/create", methods=["GET", "POST"])
@role_required("admin")
def create_room():

    form = RoomForm()

    if form.validate_on_submit():

        room = Room(
            room_code=form.room_code.data,
            room_name=form.room_name.data,
            room_type="OFFICE",
            description=form.description.data.strip() or None,
            warehouse_guard=None,
            is_active=True
        )

        try:
            db.session.add(room)
            db.session.commit()

            flash("Ruangan berhasil ditambahkan.", "success")

            return redirect(url_for("admin.rooms"))

        except IntegrityError:
            db.session.rollback()

            flash(
                "Gagal menyimpan ruangan. "
                "Kode ruangan mungkin sudah digunakan.",
                "danger"
            )

    return render_template(
        "admin/rooms/create.html",
        form=form
    )


# ==================================================
# MANAJEMEN RUANGAN - UPDATE
# ==================================================

@admin_bp.route(
    "/rooms/<int:room_id>/edit",
    methods=["GET", "POST"]
)
@role_required("admin")
def edit_room(room_id):

    room = db.session.get(Room, room_id)

    if room is None:
        abort(404)

    if room.room_type == "WAREHOUSE":
        abort(403)

    form = RoomForm(
        room=room,
        obj=room
    )

    if form.validate_on_submit():

        room.room_code = form.room_code.data
        room.room_name = form.room_name.data
        room.description = form.description.data.strip() or None

        try:
            db.session.commit()

            flash("Data ruangan berhasil diperbarui.", "success")

            return redirect(url_for("admin.rooms"))

        except IntegrityError:
            db.session.rollback()

            flash(
                "Gagal memperbarui ruangan. "
                "Pastikan kode ruangan tidak digunakan.",
                "danger"
            )

    return render_template(
        "admin/rooms/edit.html",
        form=form,
        room=room
    )


# ==================================================
# MANAJEMEN RUANGAN - DEACTIVATE
# ==================================================

@admin_bp.route(
    "/rooms/<int:room_id>/deactivate",
    methods=["POST"]
)
@role_required("admin")
def deactivate_room(room_id):

    room = db.session.get(Room, room_id)

    if room is None:
        abort(404)

    if room.room_type == "WAREHOUSE":
        abort(403)

    if not room.is_active:
        flash("Ruangan tersebut sudah nonaktif.", "warning")
        return redirect(url_for("admin.rooms"))

    assigned_user_id = db.session.scalar(
        select(User.id)
        .where(User.room_id == room.id)
        .limit(1)
    )

    if assigned_user_id is not None:
        flash(
            "Ruangan tidak dapat dinonaktifkan karena "
            "masih digunakan oleh akun staff.",
            "danger"
        )
        return redirect(url_for("admin.rooms"))

    assigned_asset_id = db.session.scalar(
        select(Asset.id)
        .where(Asset.room_id == room.id)
        .limit(1)
    )

    if assigned_asset_id is not None:
        flash(
            "Ruangan tidak dapat dinonaktifkan karena "
            "masih memiliki aset.",
            "danger"
        )
        return redirect(url_for("admin.rooms"))

    try:
        room.is_active = False
        db.session.commit()

        flash("Ruangan berhasil dinonaktifkan.", "success")

    except IntegrityError:
        db.session.rollback()

        flash(
            "Gagal menonaktifkan ruangan. "
            "Silakan periksa kembali keterkaitan data.",
            "danger"
        )

    return redirect(url_for("admin.rooms"))


# ==================================================
# MANAJEMEN KATEGORI - READ
# ==================================================

@admin_bp.route("/categories")
@role_required("admin")
def categories():

    stmt = (
        select(Category)
        .order_by(Category.category_name.asc())
    )

    categories_data = db.session.scalars(stmt).all()

    return render_template(
        "admin/categories/index.html",
        categories=categories_data
    )


# ==================================================
# MANAJEMEN KATEGORI - CREATE
# ==================================================

@admin_bp.route("/categories/create", methods=["GET", "POST"])
@role_required("admin")
def create_category():

    form = CategoryForm()

    if form.validate_on_submit():

        category = Category(
            category_name=form.category_name.data,
            description=form.description.data.strip() or None
        )

        try:
            db.session.add(category)
            db.session.commit()

            flash("Kategori berhasil ditambahkan.", "success")

            return redirect(url_for("admin.categories"))

        except IntegrityError:
            db.session.rollback()

            flash(
                "Gagal menyimpan kategori. "
                "Nama kategori mungkin sudah digunakan.",
                "danger"
            )

    return render_template(
        "admin/categories/create.html",
        form=form
    )


# ==================================================
# MANAJEMEN KATEGORI - UPDATE
# ==================================================

@admin_bp.route(
    "/categories/<int:category_id>/edit",
    methods=["GET", "POST"]
)
@role_required("admin")
def edit_category(category_id):

    category = db.session.get(Category, category_id)

    if category is None:
        abort(404)

    form = CategoryForm(
        category=category,
        obj=category
    )

    if form.validate_on_submit():

        category.category_name = form.category_name.data
        category.description = form.description.data.strip() or None

        try:
            db.session.commit()

            flash("Kategori berhasil diperbarui.", "success")

            return redirect(url_for("admin.categories"))

        except IntegrityError:
            db.session.rollback()

            flash(
                "Gagal memperbarui kategori. "
                "Nama kategori mungkin sudah digunakan.",
                "danger"
            )

    return render_template(
        "admin/categories/edit.html",
        form=form,
        category=category
    )


# ==================================================
# MANAJEMEN KATEGORI - DELETE
# ==================================================

@admin_bp.route(
    "/categories/<int:category_id>/delete",
    methods=["POST"]
)
@role_required("admin")
def delete_category(category_id):

    category = db.session.get(Category, category_id)

    if category is None:
        abort(404)

    used_item_id = db.session.scalar(
        select(Item.id)
        .where(Item.category_id == category.id)
        .limit(1)
    )

    if used_item_id is not None:
        flash(
            "Kategori tidak dapat dihapus karena "
            "masih digunakan oleh jenis barang.",
            "danger"
        )
        return redirect(url_for("admin.categories"))

    try:
        db.session.delete(category)
        db.session.commit()

        flash("Kategori berhasil dihapus.", "success")

    except IntegrityError:
        db.session.rollback()

        flash(
            "Kategori gagal dihapus karena masih "
            "memiliki keterkaitan dengan data lain.",
            "danger"
        )

    return redirect(url_for("admin.categories"))


# ==================================================
# MANAJEMEN BARANG - READ
# ==================================================

@admin_bp.route("/items")
@role_required("admin")
def items():

    stmt = (
        select(Item)
        .options(
            selectinload(Item.category)
        )
        .order_by(
            Item.is_active.desc(),
            Item.item_name.asc()
        )
    )

    items_data = db.session.scalars(stmt).all()

    return render_template(
        "admin/items/index.html",
        items=items_data
    )


# ==================================================
# MANAJEMEN BARANG - CREATE
# ==================================================

@admin_bp.route("/items/create", methods=["GET", "POST"])
@role_required("admin")
def create_item():

    form = ItemForm()

    if form.validate_on_submit():

        item = Item(
            item_code=form.item_code.data,
            item_name=form.item_name.data,
            category_id=form.category_id.data,
            brand=form.brand.data,
            model=form.model.data,
            description=form.description.data,
            is_active=True
        )

        try:
            db.session.add(item)
            db.session.commit()

            flash("Barang berhasil ditambahkan.", "success")

            return redirect(url_for("admin.items"))

        except IntegrityError:
            db.session.rollback()

            flash(
                "Gagal menyimpan barang. "
                "Kode barang mungkin sudah digunakan "
                "atau terdapat masalah keterkaitan data.",
                "danger"
            )

    return render_template(
        "admin/items/create.html",
        form=form
    )


# ==================================================
# MANAJEMEN BARANG - UPDATE
# ==================================================

@admin_bp.route(
    "/items/<int:item_id>/edit",
    methods=["GET", "POST"]
)
@role_required("admin")
def edit_item(item_id):

    item = db.session.get(Item, item_id)

    if item is None:
        abort(404)

    form = ItemForm(
        item=item,
        obj=item
    )

    if form.validate_on_submit():

        try:
            item.item_code = form.item_code.data
            item.item_name = form.item_name.data
            item.category_id = form.category_id.data
            item.brand = form.brand.data
            item.model = form.model.data
            item.description = form.description.data

            db.session.commit()

            flash("Data barang berhasil diperbarui.", "success")

            return redirect(url_for("admin.items"))

        except IntegrityError:
            db.session.rollback()

            flash(
                "Gagal memperbarui barang. "
                "Periksa kembali kode barang dan kategori.",
                "danger"
            )

    return render_template(
        "admin/items/edit.html",
        form=form,
        item=item
    )


# ==================================================
# MANAJEMEN BARANG - NONAKTIFKAN
# ==================================================

@admin_bp.route(
    "/items/<int:item_id>/deactivate",
    methods=["POST"]
)
@role_required("admin")
def deactivate_item(item_id):

    item = db.session.get(Item, item_id)

    if item is None:
        abort(404)

    if not item.is_active:
        flash("Barang sudah berstatus nonaktif.", "warning")
        return redirect(url_for("admin.items"))

    try:
        item.is_active = False
        db.session.commit()

        flash("Barang berhasil dinonaktifkan.", "success")

    except IntegrityError:
        db.session.rollback()

        flash("Gagal menonaktifkan barang.", "danger")

    return redirect(url_for("admin.items"))


# ==================================================
# MANAJEMEN BARANG - AKTIFKAN KEMBALI
# ==================================================

@admin_bp.route(
    "/items/<int:item_id>/activate",
    methods=["POST"]
)
@role_required("admin")
def activate_item(item_id):

    item = db.session.get(Item, item_id)

    if item is None:
        abort(404)

    if item.is_active:
        flash("Barang sudah berstatus aktif.", "warning")
        return redirect(url_for("admin.items"))

    try:
        item.is_active = True
        db.session.commit()

        flash("Barang berhasil diaktifkan kembali.", "success")

    except IntegrityError:
        db.session.rollback()

        flash("Gagal mengaktifkan kembali barang.", "danger")

    return redirect(url_for("admin.items"))


# ==================================================
# MANAJEMEN ASET - READ
# ==================================================

@admin_bp.route("/assets")
@role_required("admin")
def assets():

    stmt = (
        select(Asset)
        .options(
            selectinload(Asset.item).selectinload(Item.category),
            selectinload(Asset.room)
        )
        .order_by(
            Asset.created_at.desc(),
            Asset.id.desc()
        )
    )

    assets_data = db.session.scalars(stmt).all()

    return render_template(
        "admin/assets/index.html",
        assets=assets_data
    )


# ==================================================
# MANAJEMEN ASET - CREATE
# ==================================================

@admin_bp.route("/assets/create", methods=["GET", "POST"])
@role_required("admin")
def create_asset():

    form = AssetForm()

    if form.validate_on_submit():

        warehouses = db.session.scalars(
            select(Room).where(
                Room.room_type == "WAREHOUSE",
                Room.is_active.is_(True)
            )
        ).all()

        if len(warehouses) != 1:
            flash(
                "Penambahan aset dibatalkan. "
                "Gudang Utama tidak ditemukan atau "
                "terdapat lebih dari satu gudang aktif.",
                "danger"
            )

            return render_template(
                "admin/assets/create.html",
                form=form
            )

        warehouse = warehouses[0]

        item = db.session.scalar(
            select(Item).where(
                Item.id == form.item_id.data,
                Item.is_active.is_(True)
            )
        )

        if item is None:
            form.item_id.errors.append(
                "Jenis barang tidak ditemukan atau sudah nonaktif."
            )

            return render_template(
                "admin/assets/create.html",
                form=form
            )

        asset = Asset(
            inventory_number=form.inventory_number.data,
            item_id=item.id,
            serial_number=form.serial_number.data,
            room_id=warehouse.id,
            condition_status=form.condition_status.data,
            asset_status="ACTIVE",
            notes=form.notes.data
        )

        try:
            db.session.add(asset)
            db.session.commit()

            flash(
                "Aset berhasil ditambahkan ke Gudang Utama.",
                "success"
            )

            return redirect(url_for("admin.assets"))

        except IntegrityError:
            db.session.rollback()

            flash(
                "Gagal menyimpan aset. "
                "Nomor inventaris mungkin sudah digunakan "
                "atau terdapat masalah pada data terkait.",
                "danger"
            )

    return render_template(
        "admin/assets/create.html",
        form=form
    )


# ==================================================
# MANAJEMEN ASET - UPDATE
# ==================================================

@admin_bp.route(
    "/assets/<int:asset_id>/edit",
    methods=["GET", "POST"]
)
@role_required("admin")
def edit_asset(asset_id):

    asset = db.session.get(Asset, asset_id)

    if asset is None:
        abort(404)

    form = AssetForm(
        asset=asset,
        obj=asset
    )

    if form.validate_on_submit():

        item = db.session.scalar(
            select(Item).where(
                Item.id == form.item_id.data,
                Item.is_active.is_(True)
            )
        )

        if item is None:
            form.item_id.errors.append(
                "Jenis barang tidak ditemukan atau sudah nonaktif."
            )

            return render_template(
                "admin/assets/edit.html",
                form=form,
                asset=asset
            )

        try:
            asset.inventory_number = form.inventory_number.data
            asset.item_id = item.id
            asset.serial_number = form.serial_number.data
            asset.condition_status = form.condition_status.data
            asset.notes = form.notes.data

            # room_id dan asset_status sengaja tidak diubah.

            db.session.commit()

            flash("Data aset berhasil diperbarui.", "success")

            return redirect(url_for("admin.assets"))

        except IntegrityError:
            db.session.rollback()

            flash(
                "Gagal memperbarui aset. "
                "Nomor inventaris mungkin sudah digunakan "
                "atau terdapat masalah pada data terkait.",
                "danger"
            )

    return render_template(
        "admin/assets/edit.html",
        form=form,
        asset=asset
    )


# ==================================================
# MANAJEMEN ASET - NONAKTIFKAN
# ==================================================

@admin_bp.route(
    "/assets/<int:asset_id>/deactivate",
    methods=["POST"]
)
@role_required("admin")
def deactivate_asset(asset_id):

    asset = db.session.get(Asset, asset_id)

    if asset is None:
        abort(404)

    if asset.asset_status != "ACTIVE":
        flash(
            "Aset tersebut sudah berstatus DISPOSED.",
            "warning"
        )
        return redirect(url_for("admin.assets"))

    try:
        asset.asset_status = "DISPOSED"

        # room_id sengaja tidak diubah.
        # Data lokasi tetap dipertahankan.

        db.session.commit()

        flash(
            "Aset berhasil dinonaktifkan dan statusnya berubah menjadi DISPOSED.",
            "success"
        )

    except IntegrityError:
        db.session.rollback()

        flash(
            "Gagal menonaktifkan aset. Silakan periksa kembali data aset.",
            "danger"
        )

    return redirect(url_for("admin.assets"))


# ==================================================
# MANAJEMEN STAFF - READ
# ==================================================

@admin_bp.route("/staff")
@role_required("admin")
def staffs():

    stmt = (
        select(User)
        .options(
            selectinload(User.room)
        )
        .where(
            User.role == "staff"
        )
        .order_by(
            User.is_active.desc(),
            User.full_name.asc(),
            User.id.asc()
        )
    )

    staffs_data = db.session.scalars(stmt).all()

    return render_template(
        "admin/staff/index.html",
        staffs=staffs_data
    )


# ==================================================
# MANAJEMEN STAFF - CREATE
# ==================================================

@admin_bp.route("/staff/create", methods=["GET", "POST"])
@role_required("admin")
def create_staff():

    form = StaffForm()

    if form.validate_on_submit():

        # ------------------------------------------
        # PEMERIKSAAN ULANG USERNAME
        # ------------------------------------------

        existing_username = db.session.scalar(
            select(User.id)
            .where(
                db.func.lower(User.username)
                == form.username.data.lower()
            )
            .limit(1)
        )

        if existing_username is not None:
            form.username.errors.append(
                "Username sudah digunakan."
            )

            return render_template(
                "admin/staff/create.html",
                form=form
            )

        # ------------------------------------------
        # VALIDASI ULANG RUANGAN
        # ------------------------------------------

        room = db.session.get(
            Room,
            form.room_id.data
        )

        if (
            room is None
            or room.room_type != "OFFICE"
            or not room.is_active
        ):
            form.room_id.errors.append(
                "Ruangan tidak ditemukan, tidak aktif, "
                "atau tidak dapat digunakan."
            )

            return render_template(
                "admin/staff/create.html",
                form=form
            )

        # Pastikan ruangan belum ditempati staff lain.
        occupied_staff_id = db.session.scalar(
            select(User.id)
            .where(
                User.role == "staff",
                User.room_id == room.id
            )
            .limit(1)
        )

        if occupied_staff_id is not None:
            form.room_id.errors.append(
                "Ruangan tersebut sudah ditempati staff lain."
            )

            return render_template(
                "admin/staff/create.html",
                form=form
            )

        # ------------------------------------------
        # BUAT AKUN STAFF
        # ------------------------------------------

        staff = User(
            full_name=form.full_name.data,
            username=form.username.data,
            role="staff",
            room_id=room.id,
            is_active=True
        )

        # Password disimpan dalam bentuk hash.
        staff.set_password(form.password.data)

        try:
            db.session.add(staff)
            db.session.commit()

            flash(
                "Akun staff berhasil ditambahkan.",
                "success"
            )

            return redirect(url_for("admin.staffs"))

        except IntegrityError:
            db.session.rollback()

            flash(
                "Gagal menambahkan akun staff. "
                "Username atau ruangan mungkin sudah digunakan. "
                "Silakan periksa kembali data.",
                "danger"
            )

    return render_template(
        "admin/staff/create.html",
        form=form
    )


# ==================================================
# MANAJEMEN STAFF - UPDATE
# ==================================================

@admin_bp.route(
    "/staff/<int:staff_id>/edit",
    methods=["GET", "POST"]
)
@role_required("admin")
def edit_staff(staff_id):

    # ------------------------------------------
    # AMBIL DATA STAFF
    # ------------------------------------------

    staff = db.session.scalar(
        select(User)
        .options(selectinload(User.room))
        .where(
            User.id == staff_id,
            User.role == "staff"
        )
    )

    if staff is None:
        abort(404)

    # Parameter staff diperlukan untuk validasi
    # username dan pilihan ruangan saat edit.
    form = StaffForm(
        staff=staff,
        obj=staff
    )

    if form.validate_on_submit():

        # ------------------------------------------
        # PEMERIKSAAN ULANG USERNAME
        # ------------------------------------------

        existing_username = db.session.scalar(
            select(User.id)
            .where(
                db.func.lower(User.username)
                == form.username.data.lower(),
                User.id != staff.id
            )
            .limit(1)
        )

        if existing_username is not None:
            form.username.errors.append(
                "Username sudah digunakan oleh akun lain."
            )

            return render_template(
                "admin/staff/edit.html",
                form=form,
                staff=staff
            )

        # ------------------------------------------
        # VALIDASI ULANG RUANGAN
        # ------------------------------------------

        room = db.session.get(
            Room,
            form.room_id.data
        )

        if room is None:
            form.room_id.errors.append(
                "Ruangan tidak ditemukan."
            )

            return render_template(
                "admin/staff/edit.html",
                form=form,
                staff=staff
            )

        # Ruangan lama boleh tetap digunakan,
        # meskipun saat ini sudah nonaktif.
        is_current_room = room.id == staff.room_id

        if not is_current_room and (
            room.room_type != "OFFICE"
            or not room.is_active
        ):
            form.room_id.errors.append(
                "Ruangan baru harus aktif dan bertipe OFFICE."
            )

            return render_template(
                "admin/staff/edit.html",
                form=form,
                staff=staff
            )

        # Pastikan tidak ada staff lain
        # yang menggunakan ruangan tersebut.
        occupied_staff_id = db.session.scalar(
            select(User.id)
            .where(
                User.role == "staff",
                User.room_id == room.id,
                User.id != staff.id
            )
            .limit(1)
        )

        if occupied_staff_id is not None:
            form.room_id.errors.append(
                "Ruangan tersebut sudah ditempati staff lain."
            )

            return render_template(
                "admin/staff/edit.html",
                form=form,
                staff=staff
            )

        # ------------------------------------------
        # PERBARUI DATA STAFF
        # ------------------------------------------

        staff.full_name = form.full_name.data
        staff.username = form.username.data
        staff.room_id = room.id

        # Password hanya diubah jika diisi.
        if form.password.data:
            staff.set_password(form.password.data)

        # Role dan status akun tidak diubah
        # melalui fitur Edit Staff.

        try:
            db.session.commit()

            flash(
                "Data staff berhasil diperbarui.",
                "success"
            )

            return redirect(url_for("admin.staffs"))

        except IntegrityError:
            db.session.rollback()

            flash(
                "Gagal memperbarui data staff. "
                "Username atau ruangan mungkin sudah digunakan.",
                "danger"
            )

    return render_template(
        "admin/staff/edit.html",
        form=form,
        staff=staff
    )


@admin_bp.route(
    "/staff/<int:staff_id>/deactivate",
    methods=["POST"]
)
@role_required("admin")
def deactivate_staff(staff_id):

    staff = db.session.scalar(
        select(User).where(
            User.id == staff_id,
            User.role == "staff"
        )
    )

    if staff is None:
        abort(404)

    if not staff.is_active:
        flash("Akun staff tersebut sudah nonaktif.", "warning")
        return redirect(url_for("admin.staffs"))

    # Nonaktifkan akun dan lepaskan ruangan.
    staff.is_active = False
    staff.room_id = None

    try:
        db.session.commit()

        flash(
            f"Akun staff {staff.full_name} berhasil dinonaktifkan. "
            "Ruangan sekarang tersedia untuk staff lain.",
            "success"
        )

    except IntegrityError:
        db.session.rollback()

        flash(
            "Gagal menonaktifkan akun staff. Silakan periksa kembali data terkait.",
            "danger"
        )

    return redirect(url_for("admin.staffs"))
