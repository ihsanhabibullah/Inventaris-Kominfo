
import secrets

from flask import (
    render_template,
    redirect,
    url_for,
    flash,
    abort,
    current_app,
    request
)
from flask_login import current_user
from sqlalchemy import func, or_
from sqlalchemy.orm import selectinload
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.staff import staff_bp
from app.auth.permissions import role_required
from app.staff.forms import (
    StaffDistributionRequestForm,
    StaffReturnRequestForm
)

from app.models import (
    Category,
    InventoryRequest,
    DistributionRequestItem,
    ReturnRequestItem,
    Item,
    Asset,
    Room
)


# ==================================================
# DASHBOARD STAFF
# ==================================================

@staff_bp.route("/dashboard")
@role_required("staff")
def dashboard():

    staff_room_id = current_user.room_id

    # ==============================================
    # 1. TOTAL ASET AKTIF DI RUANGAN STAFF
    # ==============================================

    total_room_assets = 0

    if staff_room_id is not None:
        total_room_assets = (
            db.session.query(func.count(Asset.id))
            .filter(
                Asset.room_id == staff_room_id,
                Asset.asset_status == "ACTIVE"
            )
            .scalar()
        ) or 0

    # ==============================================
    # 2. TOTAL PERMINTAAN DISTRIBUSI MILIK STAFF
    # ==============================================

    total_distribution_requests = (
        db.session.query(func.count(InventoryRequest.id))
        .filter(
            InventoryRequest.requester_id == current_user.id,
            InventoryRequest.request_type == "DISTRIBUTION"
        )
        .scalar()
    ) or 0

    # ==============================================
    # 3. TOTAL PENGAJUAN PENGEMBALIAN MILIK STAFF
    # ==============================================

    total_return_requests = (
        db.session.query(func.count(InventoryRequest.id))
        .filter(
            InventoryRequest.requester_id == current_user.id,
            InventoryRequest.request_type == "RETURN"
        )
        .scalar()
    ) or 0

    return render_template(
        "staff/dashboard.html",
        total_room_assets=total_room_assets,
        total_distribution_requests=total_distribution_requests,
        total_return_requests=total_return_requests
    )



# ==================================================
# ASSETS - STAFF
# ==================================================

@staff_bp.route("/assets")
@role_required("staff")
def assets():
    """
    Menampilkan inventaris aset yang berada di ruangan Staff
    yang sedang login.
    """

    if not current_user.room_id:
        flash(
            "Akun Anda belum terhubung dengan ruangan aktif.",
            "warning"
        )
        return redirect(url_for("staff.dashboard"))

    staff_room = Room.query.filter_by(
        id=current_user.room_id,
        room_type="OFFICE",
        is_active=True
    ).first()

    if not staff_room:
        flash(
            "Ruangan Anda tidak ditemukan atau sudah tidak aktif.",
            "warning"
        )
        return redirect(url_for("staff.dashboard"))

    allowed_conditions = {
        "good",
        "needs_repair",
        "unusable"
    }

    selected_condition = request.args.get(
        "condition",
        ""
    ).strip().lower()

    selected_category = request.args.get(
        "category",
        ""
    ).strip()

    search_term = request.args.get(
        "q",
        ""
    ).strip()[:100]

    if selected_condition not in allowed_conditions:
        selected_condition = ""

    if selected_category:
        try:
            selected_category = int(selected_category)

            if selected_category <= 0:
                selected_category = ""

        except (TypeError, ValueError):
            selected_category = ""

    # Query dasar: hanya aset aktif di ruangan Staff.
    base_query = Asset.query.filter(
        Asset.room_id == current_user.room_id,
        Asset.asset_status == "ACTIVE"
    )

    # Ringkasan jumlah aset berdasarkan kondisi.
    condition_rows = (
        db.session.query(
            Asset.condition_status,
            func.count(Asset.id)
        )
        .filter(
            Asset.room_id == current_user.room_id,
            Asset.asset_status == "ACTIVE"
        )
        .group_by(Asset.condition_status)
        .all()
    )

    condition_counts = {
        "good": 0,
        "needs_repair": 0,
        "unusable": 0
    }

    for condition, total in condition_rows:
        condition_counts[condition] = total

    total_assets = sum(condition_counts.values())

    # Ambil kategori yang memiliki aset di ruangan Staff.
    categories = (
        Category.query
        .join(Item, Item.category_id == Category.id)
        .join(Asset, Asset.item_id == Item.id)
        .filter(
            Asset.room_id == current_user.room_id,
            Asset.asset_status == "ACTIVE"
        )
        .distinct()
        .order_by(Category.category_name.asc())
        .all()
    )

    query = base_query

    if selected_condition:
        query = query.filter(
            Asset.condition_status == selected_condition
        )

    if selected_category:
        query = query.join(
            Item,
            Asset.item_id == Item.id
        ).filter(
            Item.category_id == selected_category
        )

    if search_term:
        query = query.join(
            Item,
            Asset.item_id == Item.id
        ).filter(
            or_(
                Asset.inventory_number.ilike(
                    f"%{search_term}%"
                ),
                Asset.serial_number.ilike(
                    f"%{search_term}%"
                ),
                Item.item_name.ilike(
                    f"%{search_term}%"
                ),
                Item.item_code.ilike(
                    f"%{search_term}%"
                )
            )
        )

    assets_list = (
        query
        .options(
            selectinload(Asset.item)
            .selectinload(Item.category)
        )
        .order_by(
            Asset.created_at.desc(),
            Asset.id.desc()
        )
        .all()
    )

    return render_template(
        "staff/assets/index.html",
        assets=assets_list,
        staff_room=staff_room,
        categories=categories,
        total_assets=total_assets,
        condition_counts=condition_counts,
        selected_condition=selected_condition,
        selected_category=selected_category,
        search_term=search_term
    )


# ==================================================
# PENGAJUAN PERMINTAAN DISTRIBUSI
# ==================================================

@staff_bp.route("/requests/create", methods=["GET", "POST"])
@role_required("staff")
def create_request():

    if current_user.room_id is None:
        abort(403)

    staff_room = Room.query.filter_by(
        id=current_user.room_id,
        room_type="OFFICE",
        is_active=True
    ).first()

    if staff_room is None:
        abort(403)

    form = StaffDistributionRequestForm()

    if form.validate_on_submit():

        submitted_items = [
            {
                "item_id": entry.form.item_id.data,
                "requested_qty": entry.form.requested_qty.data
            }
            for entry in form.items.entries
        ]

        item_ids = [
            entry["item_id"]
            for entry in submitted_items
        ]

        active_items = Item.query.filter(
            Item.id.in_(item_ids),
            Item.is_active.is_(True)
        ).all()

        active_item_ids = {
            item.id for item in active_items
        }

        if (
            len(active_item_ids) != len(item_ids)
            or len(item_ids) != len(set(item_ids))
        ):
            flash(
                "Ada jenis barang yang tidak ditemukan, "
                "sudah tidak aktif, atau dipilih lebih dari sekali.",
                "danger"
            )

            return render_template(
                "staff/requests/create.html",
                form=form
            )

        try:
            request_code = None

            for _ in range(5):
                candidate = (
                    "REQ-DIST-" + secrets.token_hex(8).upper()
                )

                exists = InventoryRequest.query.filter_by(
                    request_code=candidate
                ).first()

                if not exists:
                    request_code = candidate
                    break

            if request_code is None:
                raise RuntimeError(
                    "Gagal membuat kode permintaan unik."
                )

            inventory_request = InventoryRequest(
                request_code=request_code,
                request_type="DISTRIBUTION",
                requester_id=current_user.id,
                requester_room_id=current_user.room_id,
                status="PENDING",
                reason=form.reason.data.strip()
            )

            db.session.add(inventory_request)
            db.session.flush()

            for entry in submitted_items:
                detail = DistributionRequestItem(
                    request_id=inventory_request.id,
                    item_id=entry["item_id"],
                    requested_qty=entry["requested_qty"],
                    approved_qty=0,
                    fulfilled_qty=0,
                    line_status="PENDING"
                )

                db.session.add(detail)

            db.session.commit()

            flash(
                f"Permintaan berhasil diajukan. "
                f"Kode: {request_code}",
                "success"
            )

            return redirect(url_for("staff.requests"))

        except (SQLAlchemyError, RuntimeError):
            db.session.rollback()

            current_app.logger.exception(
                "Gagal menyimpan permintaan aset Staff."
            )

            flash(
                "Permintaan gagal disimpan. "
                "Silakan coba kembali.",
                "danger"
            )

    return render_template(
        "staff/requests/create.html",
        form=form
    )


# ==================================================
# RIWAYAT PERMINTAAN STAFF
# DISTRIBUTION + RETURN
# ==================================================

@staff_bp.route("/requests")
@role_required("staff")
def requests():

    allowed_statuses = {
        "PENDING",
        "APPROVED",
        "PARTIALLY_COMPLETED",
        "COMPLETED",
        "REJECTED",
        "CANCELLED"
    }

    status_labels = {
        "PENDING": "Menunggu Pemeriksaan",
        "APPROVED": "Disetujui",
        "PARTIALLY_COMPLETED": "Dipenuhi Sebagian",
        "COMPLETED": "Selesai",
        "REJECTED": "Ditolak",
        "CANCELLED": "Dibatalkan"
    }

    status_badge_classes = {
        "PENDING": "bg-warning text-dark",
        "APPROVED": "bg-info text-dark",
        "PARTIALLY_COMPLETED": "bg-primary",
        "COMPLETED": "bg-success",
        "REJECTED": "bg-danger",
        "CANCELLED": "bg-secondary"
    }

    # ----------------------------------------------
    # Query dasar:
    # Hanya permintaan milik Staff yang sedang login.
    # Mencakup DISTRIBUTION dan RETURN.
    # ----------------------------------------------

    base_query = InventoryRequest.query.filter(
        InventoryRequest.requester_id == current_user.id,
        InventoryRequest.request_type.in_([
            "DISTRIBUTION",
            "RETURN"
        ])
    )

    # ----------------------------------------------
    # Hitung jumlah berdasarkan status.
    # Kedua jenis permintaan ikut dihitung.
    # ----------------------------------------------

    count_rows = (
        db.session.query(
            InventoryRequest.status,
            func.count(InventoryRequest.id)
        )
        .filter(
            InventoryRequest.requester_id == current_user.id,
            InventoryRequest.request_type.in_([
                "DISTRIBUTION",
                "RETURN"
            ])
        )
        .group_by(InventoryRequest.status)
        .all()
    )

    status_counts = {
        status: 0
        for status in allowed_statuses
    }

    for status, total in count_rows:
        if status in status_counts:
            status_counts[status] = total

    total_requests = sum(status_counts.values())

    # ----------------------------------------------
    # Ambil filter dari URL.
    # ----------------------------------------------

    selected_status = request.args.get(
        "status",
        ""
    ).strip().upper()

    if selected_status not in allowed_statuses:
        selected_status = ""

    search_term = request.args.get(
        "q",
        ""
    ).strip()[:100]

    # ----------------------------------------------
    # Terapkan filter.
    # ----------------------------------------------

    filtered_query = base_query

    if selected_status:
        filtered_query = filtered_query.filter(
            InventoryRequest.status == selected_status
        )

    if search_term:
        filtered_query = filtered_query.filter(
            InventoryRequest.request_code.ilike(
                f"%{search_term}%"
            )
        )

    # ----------------------------------------------
    # Ambil data kedua jenis permintaan.
    # Muat relationship item agar template tidak
    # melakukan query berulang.
    # ----------------------------------------------

    requests_list = (
        filtered_query
        .options(
            selectinload(
                InventoryRequest.distribution_items
            ),
            selectinload(
                InventoryRequest.return_items
            )
        )
        .order_by(
            InventoryRequest.requested_at.desc(),
            InventoryRequest.id.desc()
        )
        .all()
    )

    return render_template(
        "staff/requests/index.html",
        requests=requests_list,
        total_requests=total_requests,
        status_counts=status_counts,
        status_labels=status_labels,
        status_badge_classes=status_badge_classes,
        selected_status=selected_status,
        search_term=search_term
    )


# ==================================================
# DETAIL PERMINTAAN DISTRIBUSI STAFF
# ==================================================

@staff_bp.route("/requests/<int:request_id>")
@role_required("staff")
def request_detail(request_id):

    request_data = (
        InventoryRequest.query
        .filter_by(
            id=request_id,
            requester_id=current_user.id,
            request_type="DISTRIBUTION"
        )
        .options(
            selectinload(
                InventoryRequest.distribution_items
            )
        )
        .first_or_404()
    )

    return render_template(
        "staff/requests/detail.html",
        request=request_data
    )


# ==================================================
# PENGAJUAN PENGEMBALIAN ASET STAFF
# ==================================================

@staff_bp.route("/returns/create", methods=["GET", "POST"])
@role_required("staff")
def create_return_request():

    # ----------------------------------------------
    # Validasi ruangan Staff.
    # ----------------------------------------------

    if current_user.room_id is None:
        abort(403)

    staff_room = Room.query.filter_by(
        id=current_user.room_id,
        room_type="OFFICE",
        is_active=True
    ).first()

    if staff_room is None:
        abort(403)

    form = StaffReturnRequestForm(
        room_id=staff_room.id
    )

    if form.validate_on_submit():

        submitted_items = [
            {
                "asset_id": entry.form.asset_id.data,
                "reported_condition": (
                    entry.form.reported_condition.data
                )
            }
            for entry in form.items.entries
        ]

        asset_ids = [
            entry["asset_id"]
            for entry in submitted_items
        ]

        allowed_conditions = {
            "good",
            "needs_repair",
            "unusable"
        }

        # ------------------------------------------
        # Validasi awal data POST.
        # ------------------------------------------

        if (
            not asset_ids
            or len(asset_ids) != len(set(asset_ids))
            or any(
                entry["reported_condition"] not in allowed_conditions
                for entry in submitted_items
            )
        ):
            flash(
                "Data pengembalian tidak valid.",
                "danger"
            )

            return render_template(
                "staff/returns/create.html",
                form=form
            )

        try:
            # --------------------------------------
            # Kunci aset yang diajukan.
            # --------------------------------------

            locked_assets = (
                Asset.query
                .filter(
                    Asset.id.in_(asset_ids),
                    Asset.room_id == staff_room.id,
                    Asset.asset_status == "ACTIVE"
                )
                .with_for_update()
                .all()
            )

            locked_asset_ids = {
                asset.id for asset in locked_assets
            }

            if len(locked_asset_ids) != len(asset_ids):
                db.session.rollback()

                flash(
                    "Salah satu aset tidak tersedia, "
                    "sudah berubah lokasi, atau tidak lagi aktif.",
                    "danger"
                )

                return render_template(
                    "staff/returns/create.html",
                    form=form
                )

            # --------------------------------------
            # Periksa pengajuan pengembalian pending.
            # --------------------------------------

            pending_asset_rows = (
                db.session.query(ReturnRequestItem.asset_id)
                .join(
                    InventoryRequest,
                    ReturnRequestItem.request_id
                    == InventoryRequest.id
                )
                .filter(
                    ReturnRequestItem.asset_id.in_(asset_ids),
                    InventoryRequest.request_type == "RETURN",
                    InventoryRequest.status == "PENDING"
                )
                .with_for_update()
                .all()
            )

            pending_asset_ids = {
                asset_id
                for (asset_id,) in pending_asset_rows
            }

            if pending_asset_ids:
                db.session.rollback()

                flash(
                    "Salah satu aset sedang berada dalam "
                    "pengajuan pengembalian lain.",
                    "danger"
                )

                return render_template(
                    "staff/returns/create.html",
                    form=form
                )

            # --------------------------------------
            # Buat kode pengajuan unik.
            # --------------------------------------

            request_code = None

            for _ in range(5):
                candidate = (
                    "REQ-RET-" + secrets.token_hex(8).upper()
                )

                exists = InventoryRequest.query.filter_by(
                    request_code=candidate
                ).first()

                if not exists:
                    request_code = candidate
                    break

            if request_code is None:
                raise RuntimeError(
                    "Gagal membuat kode pengembalian unik."
                )

            # --------------------------------------
            # Simpan header pengembalian.
            # --------------------------------------

            inventory_request = InventoryRequest(
                request_code=request_code,
                request_type="RETURN",
                requester_id=current_user.id,
                requester_room_id=staff_room.id,
                status="PENDING",
                reason=form.reason.data.strip()
            )

            db.session.add(inventory_request)
            db.session.flush()

            # --------------------------------------
            # Simpan detail aset pengembalian.
            # --------------------------------------

            for entry in submitted_items:

                detail = ReturnRequestItem(
                    request_id=inventory_request.id,
                    asset_id=entry["asset_id"],
                    reported_condition=entry["reported_condition"],
                    line_status="PENDING"
                )

                db.session.add(detail)

            # --------------------------------------
            # Commit seluruh data.
            # --------------------------------------

            db.session.commit()

            flash(
                f"Pengajuan pengembalian berhasil dibuat. "
                f"Kode: {request_code}",
                "success"
            )

            # Arahkan ke riwayat permintaan gabungan.
            return redirect(
                url_for("staff.requests")
            )

        except (SQLAlchemyError, RuntimeError):
            db.session.rollback()

            current_app.logger.exception(
                "Gagal menyimpan pengajuan pengembalian Staff."
            )

            flash(
                "Pengajuan pengembalian gagal disimpan. "
                "Silakan coba kembali.",
                "danger"
            )

    return render_template(
        "staff/returns/create.html",
        form=form
    )


# ==================================================
# DETAIL PENGEMBALIAN STAFF
# ==================================================

@staff_bp.route("/returns/<int:request_id>")
@role_required("staff")
def return_request_detail(request_id):

    request_data = (
        InventoryRequest.query
        .filter_by(
            id=request_id,
            requester_id=current_user.id,
            request_type="RETURN"
        )
        .options(
            selectinload(
                InventoryRequest.return_items
            )
        )
        .first_or_404()
    )

    return render_template(
        "staff/returns/detail.html",
        request=request_data
    )
