from datetime import datetime, timedelta
import secrets
from flask import (
    render_template,
    redirect,
    url_for,
    flash,
    abort,
    current_app,
    request,
)
from flask_login import current_user

from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import selectinload

from app.admin import admin_bp
from app.admin.forms import (
    RoomForm,
    CategoryForm,
    ItemForm,
    AssetForm,
    StaffForm,
    StaffActivationForm,
    AdminDistributionReviewForm,
    AdminDistributionForm,
    AdminReturnReviewForm,
)
from app.models import (
    Room,
    User,
    Asset,
    Category,
    Item,
    InventoryRequest,
    DistributionRequestItem,
    ReturnRequestItem,
    InventoryTransaction,
    TransactionDetail,
)
from app.auth.permissions import role_required
from app.extensions import db


# ==================================================
# ADMIN DASHBOARD
# ==================================================


@admin_bp.route("/dashboard")
@role_required("admin")
def dashboard():
    # 1. Total aset yang masih aktif.
    active_assets_count = db.session.scalar(
        select(func.count(Asset.id)).where(
            Asset.asset_status == "ACTIVE"
        )
    ) or 0

    # 2. Total ruangan yang masih aktif.
    # Termasuk Gudang Utama.
    active_rooms_count = db.session.scalar(
        select(func.count(Room.id)).where(
            Room.is_active.is_(True)
        )
    ) or 0

    # 3. Total akun staff yang masih aktif.
    active_staff_count = db.session.scalar(
        select(func.count(User.id)).where(
            User.role == "staff",
            User.is_active.is_(True)
        )
    ) or 0

    # 4. Total permintaan yang masih menunggu.
    # Mencakup DISTRIBUTION dan RETURN.
    pending_requests_count = db.session.scalar(
        select(func.count(InventoryRequest.id)).where(
            InventoryRequest.status == "PENDING"
        )
    ) or 0

    return render_template(
        "admin/dashboard.html",
        active_assets_count=active_assets_count,
        active_rooms_count=active_rooms_count,
        active_staff_count=active_staff_count,
        pending_requests_count=pending_requests_count,
    )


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
            selectinload(InventoryRequest.requester_room),
        )
        .order_by(InventoryRequest.requested_at.desc())
    )

    requests_data = db.session.scalars(stmt).all()

    return render_template(
        "admin/requests/index.html",
        requests=requests_data,
    )


# ==================================================
# MANAJEMEN PERMINTAAN - DETAIL
# ==================================================

@admin_bp.route("/requests/<int:request_id>")
@role_required("admin")
def request_detail(request_id):
    request_data = InventoryRequest.query.filter_by(
        id=request_id
    ).first_or_404()

    return render_template(
        "admin/requests/detail.html",
        request=request_data,
    )


# ==================================================
# MANAJEMEN PERMINTAAN - REVIEW
# ==================================================

@admin_bp.route(
    "/requests/<int:request_id>/review",
    methods=["GET", "POST"],
)
@role_required("admin")
def review_request(request_id):
    request_data = db.session.get(InventoryRequest, request_id)

    if request_data is None:
        abort(404)

    if request_data.request_type != "DISTRIBUTION":
        abort(404)

    if request_data.status != "PENDING":
        flash(
            "Permintaan ini sudah diproses dan tidak dapat ditinjau ulang.",
            "warning",
        )
        return redirect(
            url_for("admin.request_detail", request_id=request_id)
        )

    detail_items = db.session.scalars(
        select(DistributionRequestItem)
        .where(
            DistributionRequestItem.request_id == request_id
        )
        .order_by(DistributionRequestItem.id.asc())
    ).all()

    if not detail_items:
        flash(
            "Permintaan tidak memiliki rincian barang.",
            "danger",
        )
        return redirect(
            url_for("admin.request_detail", request_id=request_id)
        )

    if request.method == "GET":
        form = AdminDistributionReviewForm(
            data={
                "items": [
                    {
                        "detail_id": str(item.id),
                        "approved_qty": item.requested_qty,
                        "notes": item.notes or "",
                    }
                    for item in detail_items
                ],
                "admin_notes": request_data.admin_notes or "",
            }
        )
    else:
        form = AdminDistributionReviewForm()

    if form.validate_on_submit():
        try:
            locked_request = db.session.execute(
                select(InventoryRequest)
                .where(InventoryRequest.id == request_id)
                .with_for_update()
            ).scalar_one_or_none()

            if locked_request is None:
                abort(404)

            if (
                locked_request.request_type != "DISTRIBUTION"
                or locked_request.status != "PENDING"
            ):
                db.session.rollback()
                flash(
                    "Status permintaan telah berubah. Silakan muat ulang.",
                    "warning",
                )
                return redirect(
                    url_for("admin.request_detail", request_id=request_id)
                )

            locked_items = db.session.scalars(
                select(DistributionRequestItem)
                .where(
                    DistributionRequestItem.request_id == request_id
                )
                .order_by(DistributionRequestItem.id.asc())
                .with_for_update()
            ).all()

            actual_ids = {item.id for item in locked_items}
            submitted_ids = []

            for entry in form.items.entries:
                try:
                    detail_id = int(entry.form.detail_id.data)
                except (TypeError, ValueError):
                    raise ValueError(
                        "Identitas rincian barang tidak valid."
                    )

                submitted_ids.append(detail_id)

            if (
                len(submitted_ids) != len(actual_ids)
                or len(set(submitted_ids)) != len(submitted_ids)
                or set(submitted_ids) != actual_ids
            ):
                raise ValueError(
                    "Data rincian barang tidak sesuai dengan database."
                )

            submitted_data = {
                int(entry.form.detail_id.data): entry.form
                for entry in form.items.entries
            }

            has_approved_item = False

            for item in locked_items:
                line_form = submitted_data[item.id]
                approved_qty = line_form.approved_qty.data

                if approved_qty is None or not (
                    0 <= approved_qty <= item.requested_qty
                ):
                    raise ValueError(
                        f"Jumlah persetujuan barang ID {item.id} tidak valid."
                    )

                if (
                    item.fulfilled_qty != 0
                    or item.line_status != "PENDING"
                ):
                    raise ValueError(
                        "Rincian barang sudah diproses sebelumnya."
                    )

                item.approved_qty = approved_qty
                item.notes = (
                    (line_form.notes.data or "").strip() or None
                )

                if approved_qty == 0:
                    item.line_status = "REJECTED"
                else:
                    item.line_status = "APPROVED"
                    has_approved_item = True

            locked_request.status = (
                "APPROVED" if has_approved_item else "REJECTED"
            )

            locked_request.reviewed_by = current_user.id
            locked_request.reviewed_at = datetime.now()
            locked_request.admin_notes = (
                (form.admin_notes.data or "").strip() or None
            )

            db.session.commit()

            flash(
                "Keputusan permintaan berhasil disimpan.",
                "success",
            )

            return redirect(
                url_for("admin.request_detail", request_id=request_id)
            )

        except ValueError as error:
            db.session.rollback()
            flash(str(error), "danger")

        except SQLAlchemyError:
            db.session.rollback()

            current_app.logger.exception(
                "Gagal menyimpan keputusan permintaan ID %s",
                request_id,
            )

            flash(
                "Terjadi kesalahan database. Keputusan belum disimpan.",
                "danger",
            )

    return render_template(
    "admin/requests/review.html",
    request=request_data,
    form=form,
    detail_items=detail_items,
)


# ==================================================
# MANAJEMEN PERMINTAAN PENGEMBALIAN - INSPECTION
# ==================================================

@admin_bp.route(
    "/requests/<int:request_id>/inspect-return",
    methods=["GET", "POST"],
)
@role_required("admin")
def inspect_return_request(request_id):
    # 1. Ambil permintaan pengembalian.
    request_data = db.session.scalar(
        select(InventoryRequest)
        .where(
            InventoryRequest.id == request_id,
            InventoryRequest.request_type == "RETURN",
        )
        .options(
            selectinload(InventoryRequest.requester),
            selectinload(InventoryRequest.requester_room),
        )
    )

    if request_data is None:
        abort(404)

    # 2. Hanya permintaan PENDING yang dapat diperiksa.
    if request_data.status != "PENDING":
        flash(
            "Permintaan pengembalian ini sudah diproses "
            "dan tidak dapat diperiksa ulang.",
            "warning",
        )
        return redirect(
            url_for("admin.request_detail", request_id=request_id)
        )

    # 3. Ambil seluruh rincian permintaan.
    detail_items = db.session.scalars(
        select(ReturnRequestItem)
        .where(ReturnRequestItem.request_id == request_id)
        .options(
            selectinload(ReturnRequestItem.asset)
            .selectinload(Asset.item)
        )
        .order_by(ReturnRequestItem.id.asc())
    ).all()

    if not detail_items:
        flash(
            "Permintaan pengembalian tidak memiliki rincian aset.",
            "danger",
        )
        return redirect(
            url_for("admin.request_detail", request_id=request_id)
        )

    if any(detail.line_status != "PENDING" for detail in detail_items):
        flash(
            "Ditemukan rincian aset yang sudah diproses. "
            "Pemeriksaan dibatalkan untuk menjaga konsistensi data.",
            "danger",
        )
        return redirect(
            url_for("admin.request_detail", request_id=request_id)
        )

    # 4. Siapkan form. Keputusan dan kondisi harus dipilih admin.
    if request.method == "GET":
        form = AdminReturnReviewForm(
            data={
                "items": [
                    {
                        "detail_id": str(detail.id),
                        "decision": "",
                        "received_condition": "",
                        "admin_note": "",
                    }
                    for detail in detail_items
                ],
                "admin_notes": "",
            }
        )
    else:
        form = AdminReturnReviewForm()

    if form.validate_on_submit():
        try:
            # 5. Kunci permintaan utama untuk mencegah pemeriksaan ganda.
            locked_request = db.session.execute(
                select(InventoryRequest)
                .where(InventoryRequest.id == request_id)
                .with_for_update()
            ).scalar_one_or_none()

            if locked_request is None:
                abort(404)

            if (
                locked_request.request_type != "RETURN"
                or locked_request.status != "PENDING"
            ):
                db.session.rollback()
                flash(
                    "Status permintaan telah berubah. Silakan muat ulang halaman.",
                    "warning",
                )
                return redirect(
                    url_for("admin.request_detail", request_id=request_id)
                )

            # 6. Kunci seluruh rincian permintaan.
            locked_items = db.session.scalars(
                select(ReturnRequestItem)
                .where(ReturnRequestItem.request_id == request_id)
                .order_by(ReturnRequestItem.id.asc())
                .with_for_update()
            ).all()

            if not locked_items:
                raise ValueError(
                    "Permintaan pengembalian tidak memiliki rincian aset."
                )

            # 7. Pastikan form mengirim semua ID tepat satu kali.
            actual_ids = {detail.id for detail in locked_items}
            submitted_ids = []

            for entry in form.items.entries:
                try:
                    detail_id = int(entry.form.detail_id.data)
                except (TypeError, ValueError):
                    raise ValueError("Identitas rincian aset tidak valid.")
                submitted_ids.append(detail_id)

            if (
                len(submitted_ids) != len(actual_ids)
                or len(set(submitted_ids)) != len(submitted_ids)
                or set(submitted_ids) != actual_ids
            ):
                raise ValueError(
                    "Data rincian aset tidak sesuai dengan database."
                )

            submitted_data = {
                int(entry.form.detail_id.data): entry.form
                for entry in form.items.entries
            }

            for detail in locked_items:
                if detail.line_status != "PENDING":
                    raise ValueError(
                        "Salah satu aset sudah diperiksa sebelumnya."
                    )
                if detail.received_condition is not None:
                    raise ValueError(
                        "Ditemukan kondisi penerimaan sebelum pemeriksaan."
                    )

            # 8. Pastikan Gudang Utama aktif hanya satu.
            warehouses = db.session.scalars(
                select(Room)
                .where(
                    Room.room_type == "WAREHOUSE",
                    Room.is_active.is_(True),
                )
                .order_by(Room.id.asc())
                .with_for_update()
            ).all()

            if len(warehouses) != 1:
                raise ValueError(
                    "Gudang Utama tidak ditemukan atau konfigurasi gudang tidak valid."
                )

            warehouse = warehouses[0]

            # 9. Kunci aset yang tercantum dalam permintaan.
            asset_ids = [detail.asset_id for detail in locked_items]
            if len(asset_ids) != len(set(asset_ids)):
                raise ValueError(
                    "Terdapat aset ganda dalam permintaan pengembalian."
                )

            locked_assets = db.session.scalars(
                select(Asset)
                .where(Asset.id.in_(asset_ids))
                .order_by(Asset.id.asc())
                .with_for_update()
            ).all()

            assets_by_id = {asset.id: asset for asset in locked_assets}
            if set(assets_by_id) != set(asset_ids):
                raise ValueError("Sebagian aset tidak ditemukan.")

            # 10. Validasi keputusan dan siapkan aset yang diterima.
            accepted_assets = []
            rejected_details = []

            for detail in locked_items:
                line_form = submitted_data[detail.id]
                decision = line_form.decision.data
                received_condition = line_form.received_condition.data
                admin_note = (line_form.admin_note.data or "").strip() or None
                asset = assets_by_id[detail.asset_id]

                if asset.asset_status != "ACTIVE":
                    raise ValueError(
                        f"Aset {asset.inventory_number} tidak berstatus ACTIVE."
                    )

                if asset.room_id != locked_request.requester_room_id:
                    raise ValueError(
                        f"Aset {asset.inventory_number} tidak lagi berada "
                        "di ruangan pemohon."
                    )

                if decision == "RECEIVED":
                    if received_condition not in (
                        "good", "needs_repair", "unusable"
                    ):
                        raise ValueError(
                            f"Kondisi penerimaan aset {asset.inventory_number} "
                            "tidak valid."
                        )

                    accepted_assets.append({
                        "detail": detail,
                        "asset": asset,
                        "condition_before": asset.condition_status,
                        "condition_after": received_condition,
                        "admin_note": admin_note,
                    })

                elif decision == "REJECTED":
                    if received_condition:
                        raise ValueError(
                            "Aset yang ditolak tidak boleh memiliki "
                            "kondisi penerimaan."
                        )
                    rejected_details.append({
                        "detail": detail,
                        "admin_note": admin_note,
                    })

                else:
                    raise ValueError("Keputusan pemeriksaan tidak valid.")

            if not accepted_assets and not rejected_details:
                raise ValueError("Tidak ada keputusan pemeriksaan yang dikirim.")

            # 11. Buat transaksi RETURN hanya jika ada aset diterima.
            if accepted_assets:
                transaction = InventoryTransaction(
                    transaction_code=f"TXN-RET-{secrets.token_hex(12).upper()}",
                    transaction_type="RETURN",
                    request_id=locked_request.id,
                    source_room_id=locked_request.requester_room_id,
                    destination_room_id=warehouse.id,
                    performed_by=current_user.id,
                    notes=(
                        (form.admin_notes.data or "").strip()
                        or f"Pengembalian aset dari permintaan "
                           f"{locked_request.request_code}."
                    ),
                )
                db.session.add(transaction)
                db.session.flush()

                # 12. Pindahkan aset diterima ke Gudang Utama.
                for result in accepted_assets:
                    detail = result["detail"]
                    asset = result["asset"]

                    asset.room_id = warehouse.id
                    asset.condition_status = result["condition_after"]

                    detail.line_status = "RECEIVED"
                    detail.received_condition = result["condition_after"]
                    detail.inspected_by = current_user.id
                    detail.inspected_at = datetime.now()
                    detail.admin_note = result["admin_note"]

                    db.session.add(
                        TransactionDetail(
                            transaction_id=transaction.id,
                            asset_id=asset.id,
                            condition_before=result["condition_before"],
                            condition_after=result["condition_after"],
                            notes=result["admin_note"],
                        )
                    )

            # 13. Catat aset yang ditolak tanpa memindahkan lokasinya.
            for result in rejected_details:
                detail = result["detail"]
                detail.line_status = "REJECTED"
                detail.received_condition = None
                detail.inspected_by = current_user.id
                detail.inspected_at = datetime.now()
                detail.admin_note = result["admin_note"]

            # 14. Perbarui status permintaan utama.
            accepted_count = len(accepted_assets)
            rejected_count = len(rejected_details)

            if accepted_count == len(locked_items):
                locked_request.status = "COMPLETED"
            elif rejected_count == len(locked_items):
                locked_request.status = "REJECTED"
            else:
                locked_request.status = "PARTIALLY_COMPLETED"

            locked_request.reviewed_by = current_user.id
            locked_request.reviewed_at = datetime.now()
            locked_request.admin_notes = (
                (form.admin_notes.data or "").strip() or None
            )

            # 15. Simpan perubahan aset, detail, dan transaksi secara atomik.
            db.session.commit()

            flash(
                "Pemeriksaan pengembalian berhasil disimpan. "
                f"{accepted_count} aset diterima dan "
                f"{rejected_count} aset ditolak.",
                "success",
            )
            return redirect(
                url_for("admin.request_detail", request_id=request_id)
            )

        except ValueError as error:
            db.session.rollback()
            flash(str(error), "danger")

        except IntegrityError:
            db.session.rollback()
            current_app.logger.exception(
                "Integrity error saat memeriksa pengembalian ID %s",
                request_id,
            )
            flash(
                "Pemeriksaan gagal karena terjadi konflik data.",
                "danger",
            )

        except SQLAlchemyError:
            db.session.rollback()
            current_app.logger.exception(
                "Gagal memproses pemeriksaan pengembalian permintaan ID %s",
                request_id,
            )
            flash(
                "Terjadi kesalahan database. Pemeriksaan belum disimpan.",
                "danger",
            )

    return render_template(
        "admin/requests/inspect_return.html",
        request=request_data,
        form=form,
        detail_items=detail_items,
    )




# ==================================================
# MANAJEMEN DISTRIBUSI - REQUEST
# ==================================================

@admin_bp.route(
    "/requests/<int:request_id>/distribute",
    methods=["GET", "POST"]
)
@role_required("admin")
def distribute_request(request_id):

    # 1. Ambil permintaan utama.
    # Penguncian hanya dilakukan ketika POST.
    request_query = InventoryRequest.query.filter_by(
        id=request_id,
        request_type="DISTRIBUTION"
    )

    if request.method == "POST":
        request_query = request_query.with_for_update()

    inventory_request = request_query.first_or_404()

    if inventory_request.status not in (
        "APPROVED",
        "PARTIALLY_COMPLETED"
    ):
        flash(
            "Permintaan belum disetujui atau sudah selesai.",
            "warning"
        )
        return redirect(
            url_for(
                "admin.request_detail",
                request_id=request_id
            )
        )

    # 2. Ambil seluruh detail permintaan.
    # Penguncian hanya dilakukan ketika POST.
    request_items_query = (
        DistributionRequestItem.query
        .filter_by(request_id=inventory_request.id)
        .order_by(DistributionRequestItem.id.asc())
    )

    if request.method == "POST":
        request_items_query = request_items_query.with_for_update()

    request_items = request_items_query.all()

    if not request_items:
        flash(
            "Detail permintaan barang tidak ditemukan.",
            "danger"
        )
        return redirect(
            url_for(
                "admin.request_detail",
                request_id=request_id
            )
        )

    # 3. Validasi konsistensi kuantitas dan status detail.
    for detail in request_items:

        # Validasi jumlah permintaan.
        if detail.requested_qty <= 0:
            flash(
                "Ditemukan jumlah permintaan barang yang tidak valid.",
                "danger"
            )
            return redirect(
                url_for(
                    "admin.request_detail",
                    request_id=request_id
                )
            )

        # Validasi jumlah yang disetujui.
        if (
            detail.approved_qty < 0
            or detail.approved_qty > detail.requested_qty
        ):
            flash(
                "Jumlah barang yang disetujui tidak valid.",
                "danger"
            )
            return redirect(
                url_for(
                    "admin.request_detail",
                    request_id=request_id
                )
            )

        # Validasi jumlah yang sudah didistribusikan.
        if (
            detail.fulfilled_qty < 0
            or detail.fulfilled_qty > detail.approved_qty
        ):
            flash(
                "Jumlah barang yang sudah didistribusikan tidak valid.",
                "danger"
            )
            return redirect(
                url_for(
                    "admin.request_detail",
                    request_id=request_id
                )
            )

        # Detail yang tidak disetujui harus berstatus REJECTED.
        if detail.approved_qty == 0:

            if (
                detail.fulfilled_qty != 0
                or detail.line_status != "REJECTED"
            ):
                flash(
                    "Status detail barang yang ditolak tidak konsisten.",
                    "danger"
                )
                return redirect(
                    url_for(
                        "admin.request_detail",
                        request_id=request_id
                    )
                )

            continue

        # Tentukan status yang seharusnya berdasarkan kuantitas.
        if detail.fulfilled_qty == 0:
            expected_status = "APPROVED"

        elif detail.fulfilled_qty < detail.approved_qty:
            expected_status = "PARTIALLY_FULFILLED"

        else:
            expected_status = "FULFILLED"

        if detail.line_status != expected_status:
            flash(
                "Status dan jumlah pemenuhan detail barang tidak konsisten.",
                "danger"
            )
            return redirect(
                url_for(
                    "admin.request_detail",
                    request_id=request_id
                )
            )

    # 4. Ambil detail yang disetujui.
    approved_lines = [
        detail
        for detail in request_items
        if detail.approved_qty > 0
    ]

    if not approved_lines:
        flash(
            "Tidak ada barang yang disetujui untuk didistribusikan.",
            "warning"
        )
        return redirect(
            url_for(
                "admin.request_detail",
                request_id=request_id
            )
        )

    # 5. Ambil detail yang masih memiliki sisa distribusi.
    pending_lines = [
        detail
        for detail in approved_lines
        if detail.fulfilled_qty < detail.approved_qty
    ]

    # 6. Validasi konsistensi status utama dengan agregat detail.
    total_approved_qty = sum(
        detail.approved_qty
        for detail in approved_lines
    )

    total_fulfilled_qty = sum(
        detail.fulfilled_qty
        for detail in approved_lines
    )

    total_remaining_qty = (
        total_approved_qty - total_fulfilled_qty
    )

    # APPROVED berarti belum ada distribusi yang dilakukan.
    if inventory_request.status == "APPROVED":

        if (
            total_fulfilled_qty != 0
            or total_remaining_qty <= 0
        ):
            flash(
                "Status permintaan tidak konsisten dengan jumlah distribusi.",
                "danger"
            )
            return redirect(
                url_for(
                    "admin.request_detail",
                    request_id=request_id
                )
            )

    # PARTIALLY_COMPLETED berarti sudah ada distribusi,
    # tetapi masih ada barang yang belum terpenuhi.
    elif inventory_request.status == "PARTIALLY_COMPLETED":

        if (
            total_fulfilled_qty <= 0
            or total_remaining_qty <= 0
        ):
            flash(
                "Status permintaan tidak konsisten dengan jumlah distribusi.",
                "danger"
            )
            return redirect(
                url_for(
                    "admin.request_detail",
                    request_id=request_id
                )
            )

    if not pending_lines:
        flash(
            "Seluruh barang yang disetujui sudah didistribusikan.",
            "info"
        )
        return redirect(
            url_for(
                "admin.request_detail",
                request_id=request_id
            )
        )

    # 7. Validasi gudang utama.
    # Penguncian hanya dilakukan ketika POST.
    warehouse_query = Room.query.filter_by(
        room_type="WAREHOUSE",
        is_active=True
    )

    if request.method == "POST":
        warehouse_query = warehouse_query.with_for_update()

    warehouses = warehouse_query.all()

    if len(warehouses) != 1:
        flash(
            "Gudang utama tidak ditemukan atau konfigurasi gudang tidak valid.",
            "danger"
        )
        return redirect(
            url_for(
                "admin.request_detail",
                request_id=request_id
            )
        )

    warehouse = warehouses[0]

    # 8. Validasi ruangan tujuan.
    # Penguncian hanya dilakukan ketika POST.
    destination_query = Room.query.filter_by(
        id=inventory_request.requester_room_id,
        room_type="OFFICE",
        is_active=True
    )

    if request.method == "POST":
        destination_query = destination_query.with_for_update()

    destination_room = destination_query.first()

    if destination_room is None:
        flash(
            "Ruangan tujuan tidak ditemukan atau sudah tidak aktif.",
            "danger"
        )
        return redirect(
            url_for(
                "admin.request_detail",
                request_id=request_id
            )
        )

    # 9. Validasi staff pemohon.
    # Penguncian hanya dilakukan ketika POST.
    requester_query = User.query.filter_by(
        id=inventory_request.requester_id
    )

    if request.method == "POST":
        requester_query = requester_query.with_for_update()

    requester = requester_query.first()

    if (
        requester is None
        or requester.role != "staff"
        or not requester.is_active
        or requester.room_id != destination_room.id
    ):
        flash(
            "Data staff pemohon tidak valid atau sudah berubah.",
            "danger"
        )
        return redirect(
            url_for(
                "admin.request_detail",
                request_id=request_id
            )
        )

    # 10. Siapkan form distribusi.
    form = AdminDistributionForm(
        request_items=pending_lines,
        warehouse_id=warehouse.id
    )

    if form.validate_on_submit():

        try:
            # 11. Cocokkan detail_id yang dikirim dengan
            # seluruh detail yang boleh didistribusikan.
            expected_detail_ids = {
                detail.id
                for detail in pending_lines
            }

            submitted_detail_ids = [
                entry.form.detail_id.data
                for entry in form.items
            ]

            if len(submitted_detail_ids) != len(
                set(submitted_detail_ids)
            ):
                raise ValueError(
                    "Detail barang dikirim lebih dari satu kali."
                )

            try:
                submitted_detail_ids = {
                    int(detail_id)
                    for detail_id in submitted_detail_ids
                }
            except (TypeError, ValueError):
                raise ValueError(
                    "ID detail barang tidak valid."
                )

            if submitted_detail_ids != expected_detail_ids:
                raise ValueError(
                    "Data detail barang tidak sesuai dengan permintaan."
                )

            details_by_id = {
                detail.id: detail
                for detail in pending_lines
            }

            # 12. Kumpulkan aset berdasarkan detail barang.
            selected_ids = []
            selected_by_detail = {}

            for entry in form.items:

                detail_id = int(entry.form.detail_id.data)
                asset_ids = entry.form.asset_ids.data or []

                if len(asset_ids) != len(set(asset_ids)):
                    raise ValueError(
                        "Terdapat aset yang dipilih lebih dari satu kali."
                    )

                detail = details_by_id[detail_id]

                remaining_qty = (
                    detail.approved_qty - detail.fulfilled_qty
                )

                if len(asset_ids) > remaining_qty:
                    raise ValueError(
                        f"Jumlah aset untuk {detail.item.item_name} "
                        "melebihi sisa jumlah yang disetujui."
                    )

                selected_by_detail[detail_id] = asset_ids
                selected_ids.extend(asset_ids)

            # 13. Pastikan tidak ada aset yang dipilih
            # pada lebih dari satu kelompok.
            if len(selected_ids) != len(set(selected_ids)):
                raise ValueError(
                    "Aset yang sama tidak boleh dipilih untuk beberapa barang."
                )

            if not selected_ids:
                raise ValueError(
                    "Pilih minimal satu aset untuk didistribusikan."
                )

            # 14. Kunci seluruh aset yang dipilih.
            selected_assets = (
                Asset.query
                .filter(Asset.id.in_(selected_ids))
                .order_by(Asset.id.asc())
                .with_for_update()
                .all()
            )

            assets_by_id = {
                asset.id: asset
                for asset in selected_assets
            }

            if set(assets_by_id) != set(selected_ids):
                raise ValueError(
                    "Sebagian aset tidak ditemukan atau pilihan tidak valid."
                )

            # 15. Validasi aset berdasarkan detail masing-masing.
            grouped_assets = {}

            for detail_id, asset_ids in selected_by_detail.items():

                detail = details_by_id[detail_id]
                grouped_assets[detail_id] = []

                for asset_id in asset_ids:

                    asset = assets_by_id[asset_id]

                    if asset.item_id != detail.item_id:
                        raise ValueError(
                            "Aset yang dipilih tidak sesuai dengan jenis "
                            "barang pada kelompoknya."
                        )

                    if asset.room_id != warehouse.id:
                        raise ValueError(
                            f"Aset {asset.inventory_number} "
                            "tidak berada di gudang."
                        )

                    if asset.asset_status != "ACTIVE":
                        raise ValueError(
                            f"Aset {asset.inventory_number} "
                            "sudah tidak aktif."
                        )

                    if asset.condition_status != "good":
                        raise ValueError(
                            f"Aset {asset.inventory_number} "
                            "tidak dalam kondisi baik."
                        )

                    grouped_assets[detail_id].append(asset)

            # 16. Buat header transaksi distribusi.
            transaction = InventoryTransaction(
                transaction_code=(
                    f"TXN-DIS-{secrets.token_hex(12).upper()}"
                ),
                transaction_type="DISTRIBUTION",
                request_id=inventory_request.id,
                source_room_id=warehouse.id,
                destination_room_id=destination_room.id,
                performed_by=current_user.id,
                notes=(form.notes.data or "").strip() or None
            )

            db.session.add(transaction)
            db.session.flush()

            # 17. Pindahkan aset dan catat detail transaksi.
            for assets in grouped_assets.values():

                for asset in assets:

                    old_condition = asset.condition_status

                    asset.room_id = destination_room.id

                    db.session.add(
                        TransactionDetail(
                            transaction_id=transaction.id,
                            asset_id=asset.id,
                            condition_before=old_condition,
                            condition_after=asset.condition_status,
                            notes=None
                        )
                    )

            # 18. Perbarui jumlah pemenuhan.
            for detail_id, assets in grouped_assets.items():

                detail = details_by_id[detail_id]
                distributed_qty = len(assets)

                if distributed_qty == 0:
                    continue

                detail.fulfilled_qty += distributed_qty

                if detail.fulfilled_qty == detail.approved_qty:
                    detail.line_status = "FULFILLED"

                else:
                    detail.line_status = "PARTIALLY_FULFILLED"

            # 19. Perbarui status permintaan utama.
            all_fulfilled = all(
                detail.fulfilled_qty == detail.approved_qty
                for detail in approved_lines
            )

            if all_fulfilled:
                inventory_request.status = "COMPLETED"

            else:
                inventory_request.status = "PARTIALLY_COMPLETED"

            # 20. Simpan seluruh perubahan secara atomik.
            db.session.commit()

            flash(
                "Distribusi aset berhasil dicatat.",
                "success"
            )

            return redirect(
                url_for(
                    "admin.request_detail",
                    request_id=request_id
                )
            )

        except ValueError as e:
            db.session.rollback()
            flash(str(e), "warning")

        except IntegrityError:
            db.session.rollback()
            current_app.logger.exception(
                "Integrity error saat distribusi aset."
            )
            flash(
                "Distribusi gagal karena terjadi konflik data.",
                "danger"
            )

        except SQLAlchemyError:
            db.session.rollback()
            current_app.logger.exception(
                "Database error saat distribusi aset."
            )
            flash(
                "Terjadi kesalahan database saat distribusi aset.",
                "danger"
            )

    return render_template(
        "admin/requests/distribute.html",
        form=form,
        inventory_request=inventory_request,
        request_items=pending_lines,
        warehouse=warehouse,
        destination_room=destination_room
    )


# ==================================================
# MANAJEMEN RUANGAN - READ
# ==================================================

@admin_bp.route("/rooms")
@role_required("admin")
def rooms():
    stmt = (
        select(Room)
        .options(selectinload(Room.assigned_user))
        .order_by(
            Room.room_type.asc(),
            Room.room_name.asc(),
        )
    )

    rooms_data = db.session.scalars(stmt).all()

    return render_template(
        "admin/rooms/index.html",
        rooms=rooms_data,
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
            is_active=True,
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
                "danger",
            )

    return render_template(
        "admin/rooms/create.html",
        form=form,
    )


# ==================================================
# MANAJEMEN RUANGAN - UPDATE
# ==================================================

@admin_bp.route(
    "/rooms/<int:room_id>/edit",
    methods=["GET", "POST"],
)
@role_required("admin")
def edit_room(room_id):
    room = db.session.get(Room, room_id)

    if room is None:
        abort(404)

    if room.room_type == "WAREHOUSE":
        abort(403)

    form = RoomForm(room=room, obj=room)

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
                "danger",
            )

    return render_template(
        "admin/rooms/edit.html",
        form=form,
        room=room,
    )


# ==================================================
# MANAJEMEN RUANGAN - DEACTIVATE
# ==================================================

@admin_bp.route(
    "/rooms/<int:room_id>/deactivate",
    methods=["POST"],
)
@role_required("admin")
def deactivate_room(room_id):
    try:
        room = db.session.scalar(
            select(Room)
            .where(Room.id == room_id)
            .with_for_update()
        )

        if room is None:
            db.session.rollback()
            abort(404)

        if room.room_type == "WAREHOUSE":
            db.session.rollback()
            abort(403)

        if not room.is_active:
            db.session.rollback()
            flash(
                "Ruangan tersebut sudah nonaktif.",
                "warning",
            )
            return redirect(url_for("admin.rooms"))

        assigned_user_id = db.session.scalar(
            select(User.id)
            .where(User.room_id == room.id)
            .limit(1)
        )

        if assigned_user_id is not None:
            db.session.rollback()
            flash(
                "Ruangan tidak dapat dinonaktifkan karena "
                "masih digunakan oleh akun staff.",
                "danger",
            )
            return redirect(url_for("admin.rooms"))

        assigned_asset_id = db.session.scalar(
            select(Asset.id)
            .where(Asset.room_id == room.id)
            .limit(1)
        )

        if assigned_asset_id is not None:
            db.session.rollback()
            flash(
                "Ruangan tidak dapat dinonaktifkan karena "
                "masih memiliki aset.",
                "danger",
            )
            return redirect(url_for("admin.rooms"))

        room.is_active = False
        db.session.commit()

        flash("Ruangan berhasil dinonaktifkan.", "success")

    except IntegrityError:
        db.session.rollback()

        flash(
            "Gagal menonaktifkan ruangan. "
            "Silakan periksa kembali keterkaitan data.",
            "danger",
        )

    return redirect(url_for("admin.rooms"))


# ==================================================
# MANAJEMEN RUANGAN - DETAIL
# ==================================================

@admin_bp.route("/rooms/<int:room_id>")
@role_required("admin")
def room_detail(room_id):
    room_stmt = (
        select(Room)
        .where(Room.id == room_id)
        .options(selectinload(Room.assigned_user))
    )

    room = db.session.scalar(room_stmt)

    if room is None:
        abort(404)

    asset_stmt = (
        select(Asset)
        .where(Asset.room_id == room_id)
        .options(
            selectinload(Asset.item).selectinload(Item.category)
        )
        .order_by(Asset.inventory_number.asc())
    )

    assets = db.session.scalars(asset_stmt).all()

    return render_template(
        "admin/rooms/detail.html",
        room=room,
        assets=assets,
    )


# ==================================================
# MANAJEMEN RUANGAN - ACTIVATE
# ==================================================

@admin_bp.route(
    "/rooms/<int:room_id>/activate",
    methods=["POST"],
)
@role_required("admin")
def activate_room(room_id):
    try:
        room = db.session.scalar(
            select(Room)
            .where(Room.id == room_id)
            .with_for_update()
        )

        if room is None:
            db.session.rollback()
            abort(404)

        if room.room_type == "WAREHOUSE":
            db.session.rollback()
            abort(403)

        if room.room_type != "OFFICE":
            db.session.rollback()
            abort(400)

        if room.is_active:
            db.session.rollback()

            flash(
                "Ruangan tersebut sudah aktif.",
                "warning",
            )

            return redirect(url_for("admin.rooms"))

        room.is_active = True
        db.session.commit()

        flash(
            f"Ruangan {room.room_name} berhasil diaktifkan kembali.",
            "success",
        )

    except IntegrityError:
        db.session.rollback()

        current_app.logger.exception(
            "Gagal mengaktifkan ruangan ID %s",
            room_id,
        )

        flash(
            "Gagal mengaktifkan kembali ruangan. "
            "Silakan periksa kembali data ruangan.",
            "danger",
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
        categories=categories_data,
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
            description=form.description.data.strip() or None,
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
                "danger",
            )

    return render_template(
        "admin/categories/create.html",
        form=form,
    )


# ==================================================
# MANAJEMEN KATEGORI - UPDATE
# ==================================================

@admin_bp.route(
    "/categories/<int:category_id>/edit",
    methods=["GET", "POST"],
)
@role_required("admin")
def edit_category(category_id):
    category = db.session.get(Category, category_id)

    if category is None:
        abort(404)

    form = CategoryForm(category=category, obj=category)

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
                "danger",
            )

    return render_template(
        "admin/categories/edit.html",
        form=form,
        category=category,
    )


# ==================================================
# MANAJEMEN KATEGORI - DELETE
# ==================================================

@admin_bp.route(
    "/categories/<int:category_id>/delete",
    methods=["POST"],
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
            "danger",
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
            "danger",
        )

    return redirect(url_for("admin.categories"))


# ==================================================
# MANAJEMEN KATEGORI - DETAIL
# ==================================================

@admin_bp.route("/categories/<int:category_id>")
@role_required("admin")
def category_detail(category_id):
    category = db.session.get(Category, category_id)

    if category is None:
        abort(404)

    stmt = (
        select(
            Item,
            func.count(Asset.id).label("asset_count"),
        )
        .outerjoin(
            Asset,
            Asset.item_id == Item.id,
        )
        .where(
            Item.category_id == category.id,
        )
        .group_by(Item.id)
        .order_by(Item.item_name.asc())
    )

    items_data = db.session.execute(stmt).all()

    return render_template(
        "admin/categories/detail.html",
        category=category,
        items=items_data,
    )


# ==================================================
# MANAJEMEN BARANG - READ
# ==================================================

@admin_bp.route("/items")
@role_required("admin")
def items():
    stmt = (
        select(Item)
        .options(selectinload(Item.category))
        .order_by(
            Item.is_active.desc(),
            Item.item_name.asc(),
        )
    )

    items_data = db.session.scalars(stmt).all()

    return render_template(
        "admin/items/index.html",
        items=items_data,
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
            is_active=True,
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
                "danger",
            )

    return render_template(
        "admin/items/create.html",
        form=form,
    )


# ==================================================
# MANAJEMEN BARANG - UPDATE
# ==================================================

@admin_bp.route(
    "/items/<int:item_id>/edit",
    methods=["GET", "POST"],
)
@role_required("admin")
def edit_item(item_id):
    item = db.session.get(Item, item_id)

    if item is None:
        abort(404)

    form = ItemForm(item=item, obj=item)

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
                "danger",
            )

    return render_template(
        "admin/items/edit.html",
        form=form,
        item=item,
    )


# ==================================================
# MANAJEMEN BARANG - NONAKTIFKAN
# ==================================================

@admin_bp.route(
    "/items/<int:item_id>/deactivate",
    methods=["POST"],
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
    methods=["POST"],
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
# MANAJEMEN BARANG - DETAIL
# ==================================================

@admin_bp.route("/items/<int:item_id>")
@role_required("admin")
def item_detail(item_id):
    stmt = (
        select(Item)
        .options(selectinload(Item.category))
        .where(Item.id == item_id)
    )

    item = db.session.scalar(stmt)

    if item is None:
        abort(404)

    assets_stmt = (
        select(Asset)
        .options(selectinload(Asset.room))
        .where(Asset.item_id == item.id)
        .order_by(
            Asset.created_at.desc(),
            Asset.id.desc(),
        )
    )

    assets_data = db.session.scalars(assets_stmt).all()

    return render_template(
        "admin/items/detail.html",
        item=item,
        assets=assets_data,
    )



# ==================================================
# MANAJEMEN ASET - READ
# ==================================================

@admin_bp.route("/assets")
@role_required("admin")
def assets():
    # Ambil parameter filter dari URL.
    category_id = request.args.get("category_id", "").strip()
    asset_status = request.args.get("status", "").strip().upper()
    condition_status = request.args.get("condition", "").strip()

    # Query utama.
    stmt = (
        select(Asset)
        .join(Asset.item)
        .options(
            selectinload(Asset.item).selectinload(Item.category),
            selectinload(Asset.room),
        )
    )

    # FILTER KATEGORI
    if category_id:
        try:
            category_id = int(category_id)
            stmt = stmt.where(Item.category_id == category_id)
        except ValueError:
            category_id = ""

    # FILTER STATUS ASET
    allowed_asset_statuses = {"ACTIVE", "DISPOSED"}

    if asset_status in allowed_asset_statuses:
        stmt = stmt.where(
            Asset.asset_status == asset_status
        )
    else:
        asset_status = ""

    # FILTER KONDISI BARANG
    allowed_conditions = {
        "good",
        "needs_repair",
        "unusable",
    }

    if condition_status in allowed_conditions:
        stmt = stmt.where(
            Asset.condition_status == condition_status
        )
    else:
        condition_status = ""

    # URUTKAN ASET TERBARU
    stmt = stmt.order_by(
        Asset.created_at.desc(),
        Asset.id.desc(),
    )

    # EKSEKUSI QUERY
    assets_data = db.session.scalars(stmt).all()

    # AMBIL DATA KATEGORI UNTUK DROPDOWN
    categories_data = db.session.scalars(
        select(Category).order_by(
            Category.category_name.asc()
        )
    ).all()

    return render_template(
        "admin/assets/index.html",
        assets=assets_data,
        categories=categories_data,
        selected_category_id=category_id,
        selected_status=asset_status,
        selected_condition=condition_status,
    )



# ==================================================
# MANAJEMEN ASET - CREATE
# ==================================================


@admin_bp.route("/assets/create", methods=["GET", "POST"])
@role_required("admin")
def create_asset():
    form = AssetForm()

    if form.validate_on_submit():
        try:
            # 1. Pastikan hanya ada satu Gudang Utama aktif.
            warehouses = db.session.scalars(
                select(Room)
                .where(
                    Room.room_type == "WAREHOUSE",
                    Room.is_active.is_(True),
                )
                .with_for_update()
            ).all()

            if len(warehouses) != 1:
                db.session.rollback()

                flash(
                    "Penambahan aset dibatalkan. "
                    "Gudang Utama tidak ditemukan atau "
                    "terdapat lebih dari satu gudang aktif.",
                    "danger",
                )

                return render_template(
                    "admin/assets/create.html",
                    form=form,
                )

            warehouse = warehouses[0]

            # 2. Pastikan jenis barang masih aktif.
            item = db.session.scalar(
                select(Item).where(
                    Item.id == form.item_id.data,
                    Item.is_active.is_(True),
                )
            )

            if item is None:
                db.session.rollback()

                form.item_id.errors.append(
                    "Jenis barang tidak ditemukan atau sudah nonaktif."
                )

                return render_template(
                    "admin/assets/create.html",
                    form=form,
                )

            # 3. Buat aset baru di Gudang Utama.
            asset = Asset(
                inventory_number=form.inventory_number.data,
                item_id=item.id,
                serial_number=form.serial_number.data,
                room_id=warehouse.id,
                condition_status=form.condition_status.data,
                asset_status="ACTIVE",
                notes=form.notes.data,
            )

            db.session.add(asset)

            # Simpan sementara untuk memperoleh asset.id.
            # Belum melakukan commit.
            db.session.flush()

            # 4. Buat kode transaksi penerimaan.
            transaction_code = (
                f"TXN-REC-{secrets.token_hex(12).upper()}"
            )

            # 5. Buat header transaksi RECEIPT.
            transaction = InventoryTransaction(
                transaction_code=transaction_code,
                transaction_type="RECEIPT",
                request_id=None,
                source_room_id=None,
                destination_room_id=warehouse.id,
                performed_by=current_user.id,
                notes="Penerimaan aset baru ke Gudang Utama.",
            )

            db.session.add(transaction)
            db.session.flush()

            # 6. Buat detail transaksi.
            transaction_detail = TransactionDetail(
                transaction_id=transaction.id,
                asset_id=asset.id,
                condition_before=None,
                condition_after=asset.condition_status,
                notes=None,
            )

            db.session.add(transaction_detail)

            # 7. Commit seluruh perubahan sekaligus.
            db.session.commit()

            flash(
                "Aset berhasil ditambahkan ke Gudang Utama "
                "dan transaksi penerimaan berhasil dicatat.",
                "success",
            )

            return redirect(url_for("admin.assets"))

        except IntegrityError:
            db.session.rollback()

            flash(
                "Gagal menyimpan aset atau transaksi penerimaan. "
                "Periksa nomor inventaris dan kode transaksi.",
                "danger",
            )

        except SQLAlchemyError:
            db.session.rollback()

            current_app.logger.exception(
                "Gagal mencatat transaksi penerimaan aset."
            )

            flash(
                "Terjadi kesalahan database saat menyimpan aset "
                "dan transaksi penerimaan.",
                "danger",
            )

    return render_template(
        "admin/assets/create.html",
        form=form,
    )


# ==================================================
# MANAJEMEN ASET - UPDATE
# ==================================================

@admin_bp.route(
    "/assets/<int:asset_id>/edit",
    methods=["GET", "POST"],
)
@role_required("admin")
def edit_asset(asset_id):
    asset = db.session.get(Asset, asset_id)

    if asset is None:
        abort(404)

    form = AssetForm(asset=asset, obj=asset)

    if form.validate_on_submit():
        item = db.session.scalar(
            select(Item).where(
                Item.id == form.item_id.data,
                Item.is_active.is_(True),
            )
        )

        if item is None:
            form.item_id.errors.append(
                "Jenis barang tidak ditemukan atau sudah nonaktif."
            )

            return render_template(
                "admin/assets/edit.html",
                form=form,
                asset=asset,
            )

        try:
            asset.inventory_number = form.inventory_number.data
            asset.item_id = item.id
            asset.serial_number = form.serial_number.data
            asset.condition_status = form.condition_status.data
            asset.notes = form.notes.data

            db.session.commit()

            flash("Data aset berhasil diperbarui.", "success")
            return redirect(url_for("admin.assets"))

        except IntegrityError:
            db.session.rollback()

            flash(
                "Gagal memperbarui aset. "
                "Nomor inventaris mungkin sudah digunakan "
                "atau terdapat masalah pada data terkait.",
                "danger",
            )

    return render_template(
        "admin/assets/edit.html",
        form=form,
        asset=asset,
    )


# ==================================================
# MANAJEMEN ASET - NONAKTIFKAN
# ==================================================

@admin_bp.route(
    "/assets/<int:asset_id>/deactivate",
    methods=["POST"],
)
@role_required("admin")
def deactivate_asset(asset_id):
    try:
        asset = db.session.scalar(
            select(Asset)
            .where(Asset.id == asset_id)
            .with_for_update()
        )

        if asset is None:
            db.session.rollback()
            abort(404)

        if asset.asset_status != "ACTIVE":
            db.session.rollback()
            flash(
                "Aset tersebut sudah berstatus DISPOSED.",
                "warning",
            )
            return redirect(url_for("admin.assets"))

        asset.asset_status = "DISPOSED"
        db.session.commit()

        flash(
            "Aset berhasil dinonaktifkan dan statusnya "
            "berubah menjadi DISPOSED.",
            "success",
        )

    except IntegrityError:
        db.session.rollback()

        flash(
            "Gagal menonaktifkan aset. "
            "Silakan periksa kembali data aset.",
            "danger",
        )

    return redirect(url_for("admin.assets"))


# ==================================================
# MANAJEMEN ASET - AKTIFKAN KEMBALI
# ==================================================

@admin_bp.route(
    "/assets/<int:asset_id>/activate",
    methods=["POST"],
)
@role_required("admin")
def activate_asset(asset_id):
    try:
        asset = db.session.scalar(
            select(Asset)
            .where(Asset.id == asset_id)
            .with_for_update()
        )

        if asset is None:
            db.session.rollback()
            abort(404)

        if asset.asset_status != "DISPOSED":
            db.session.rollback()

            flash(
                "Aset tersebut sudah berstatus ACTIVE.",
                "warning",
            )

            return redirect(url_for("admin.assets"))

        if asset.room_id is None:
            db.session.rollback()

            flash(
                "Aset tidak dapat dipulihkan karena "
                "belum memiliki lokasi.",
                "danger",
            )

            return redirect(url_for("admin.assets"))

        room = db.session.scalar(
            select(Room)
            .where(Room.id == asset.room_id)
            .with_for_update()
        )

        if room is None:
            db.session.rollback()

            flash(
                "Aset tidak dapat dipulihkan karena "
                "ruangan tidak ditemukan.",
                "danger",
            )

            return redirect(url_for("admin.assets"))

        if not room.is_active:
            db.session.rollback()

            flash(
                "Aset tidak dapat dipulihkan karena "
                "ruangan tempat aset berada sudah nonaktif.",
                "danger",
            )

            return redirect(url_for("admin.assets"))

        if room.room_type not in ("WAREHOUSE", "OFFICE"):
            db.session.rollback()

            flash(
                "Aset tidak dapat dipulihkan karena "
                "jenis ruangannya tidak valid.",
                "danger",
            )

            return redirect(url_for("admin.assets"))

        asset.asset_status = "ACTIVE"
        db.session.commit()

        flash(
            "Aset berhasil diaktifkan kembali.",
            "success",
        )

    except IntegrityError:
        db.session.rollback()

        flash(
            "Gagal mengaktifkan kembali aset. "
            "Silakan periksa kembali data aset.",
            "danger",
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
        .options(selectinload(User.room))
        .where(User.role == "staff")
        .order_by(
            User.is_active.desc(),
            User.full_name.asc(),
            User.id.asc(),
        )
    )

    staffs_data = db.session.scalars(stmt).all()

    return render_template(
        "admin/staff/index.html",
        staffs=staffs_data,
    )


# ==================================================
# MANAJEMEN STAFF - CREATE
# ==================================================

@admin_bp.route("/staff/create", methods=["GET", "POST"])
@role_required("admin")
def create_staff():
    form = StaffForm()

    if form.validate_on_submit():
        try:
            existing_username = db.session.scalar(
                select(User.id)
                .where(
                    db.func.lower(User.username)
                    == form.username.data.lower()
                )
                .limit(1)
            )

            if existing_username is not None:
                db.session.rollback()
                form.username.errors.append(
                    "Username sudah digunakan."
                )

                return render_template(
                    "admin/staff/create.html",
                    form=form,
                )

            room = db.session.scalar(
                select(Room)
                .where(
                    Room.id == form.room_id.data,
                    Room.room_type == "OFFICE",
                    Room.is_active.is_(True),
                )
                .with_for_update()
            )

            if room is None:
                db.session.rollback()
                form.room_id.errors.append(
                    "Ruangan tidak ditemukan, tidak aktif, "
                    "atau tidak dapat digunakan."
                )

                return render_template(
                    "admin/staff/create.html",
                    form=form,
                )

            occupied_staff_id = db.session.scalar(
                select(User.id)
                .where(
                    User.role == "staff",
                    User.room_id == room.id,
                )
                .limit(1)
            )

            if occupied_staff_id is not None:
                db.session.rollback()
                form.room_id.errors.append(
                    "Ruangan tersebut sudah ditempati staff lain."
                )

                return render_template(
                    "admin/staff/create.html",
                    form=form,
                )

            staff = User(
                full_name=form.full_name.data,
                username=form.username.data,
                role="staff",
                room_id=room.id,
                is_active=True,
            )

            staff.set_password(form.password.data)

            db.session.add(staff)
            db.session.commit()

            flash("Akun staff berhasil ditambahkan.", "success")
            return redirect(url_for("admin.staffs"))

        except IntegrityError:
            db.session.rollback()

            flash(
                "Gagal menambahkan akun staff. "
                "Username atau ruangan mungkin sudah digunakan. "
                "Silakan periksa kembali data.",
                "danger",
            )

    return render_template(
        "admin/staff/create.html",
        form=form,
    )


# ==================================================
# MANAJEMEN STAFF - UPDATE
# ==================================================

@admin_bp.route(
    "/staff/<int:staff_id>/edit",
    methods=["GET", "POST"],
)
@role_required("admin")
def edit_staff(staff_id):
    initial_staff = db.session.scalar(
        select(User)
        .options(selectinload(User.room))
        .where(
            User.id == staff_id,
            User.role == "staff",
        )
    )

    if initial_staff is None:
        abort(404)

    form = StaffForm(staff=initial_staff, obj=initial_staff)

    if form.validate_on_submit():
        try:
            initial_room_id = initial_staff.room_id
            target_room_id = form.room_id.data

            room_ids = set()

            if initial_room_id is not None:
                room_ids.add(initial_room_id)

            if target_room_id is not None:
                room_ids.add(target_room_id)

            locked_rooms = db.session.scalars(
                select(Room)
                .where(Room.id.in_(sorted(room_ids)))
                .order_by(Room.id.asc())
                .with_for_update()
            ).all()

            rooms_by_id = {
                room.id: room for room in locked_rooms
            }

            staff = db.session.scalar(
                select(User)
                .where(
                    User.id == staff_id,
                    User.role == "staff",
                )
                .with_for_update()
            )

            if staff is None:
                db.session.rollback()
                abort(404)

            if (
                staff.is_active != initial_staff.is_active
                or staff.room_id != initial_room_id
            ):
                db.session.rollback()

                flash(
                    "Data staff berubah saat proses berlangsung. "
                    "Silakan muat ulang halaman dan coba kembali.",
                    "warning",
                )

                return redirect(url_for("admin.staffs"))

            existing_username = db.session.scalar(
                select(User.id)
                .where(
                    db.func.lower(User.username)
                    == form.username.data.lower(),
                    User.id != staff.id,
                )
                .limit(1)
            )

            if existing_username is not None:
                db.session.rollback()

                form.username.errors.append(
                    "Username sudah digunakan oleh akun lain."
                )

                return render_template(
                    "admin/staff/edit.html",
                    form=form,
                    staff=initial_staff,
                )

            if staff.is_active:
                room = rooms_by_id.get(target_room_id)

                if room is None:
                    db.session.rollback()

                    form.room_id.errors.append(
                        "Ruangan tidak ditemukan."
                    )

                    return render_template(
                        "admin/staff/edit.html",
                        form=form,
                        staff=initial_staff,
                    )

                if (
                    room.id != staff.room_id
                    and (
                        room.room_type != "OFFICE"
                        or not room.is_active
                    )
                ):
                    db.session.rollback()

                    form.room_id.errors.append(
                        "Ruangan baru harus aktif dan bertipe OFFICE."
                    )

                    return render_template(
                        "admin/staff/edit.html",
                        form=form,
                        staff=initial_staff,
                    )

                occupied_staff_id = db.session.scalar(
                    select(User.id)
                    .where(
                        User.role == "staff",
                        User.room_id == room.id,
                        User.id != staff.id,
                    )
                    .limit(1)
                )

                if occupied_staff_id is not None:
                    db.session.rollback()

                    form.room_id.errors.append(
                        "Ruangan tersebut sudah ditempati staff lain."
                    )

                    return render_template(
                        "admin/staff/edit.html",
                        form=form,
                        staff=initial_staff,
                    )

                new_room_id = room.id

            else:
                new_room_id = None

            staff.full_name = form.full_name.data
            staff.username = form.username.data
            staff.room_id = new_room_id

            if form.password.data:
                staff.set_password(form.password.data)

            db.session.commit()

            flash(
                "Data staff berhasil diperbarui.",
                "success",
            )

            return redirect(url_for("admin.staffs"))

        except IntegrityError:
            db.session.rollback()

            flash(
                "Gagal memperbarui data staff. "
                "Username atau ruangan mungkin sudah digunakan.",
                "danger",
            )

    return render_template(
        "admin/staff/edit.html",
        form=form,
        staff=initial_staff,
    )


# ==================================================
# MANAJEMEN STAFF - DEACTIVATE
# ==================================================

@admin_bp.route(
    "/staff/<int:staff_id>/deactivate",
    methods=["POST"],
)
@role_required("admin")
def deactivate_staff(staff_id):
    try:
        initial_staff = db.session.scalar(
            select(User)
            .where(
                User.id == staff_id,
                User.role == "staff",
            )
        )

        if initial_staff is None:
            abort(404)

        initial_room_id = initial_staff.room_id

        if initial_room_id is not None:
            room = db.session.scalar(
                select(Room)
                .where(Room.id == initial_room_id)
                .with_for_update()
            )

            if room is None:
                db.session.rollback()

                flash(
                    "Ruangan staff tidak ditemukan. "
                    "Penonaktifan dibatalkan.",
                    "danger",
                )

                return redirect(url_for("admin.staffs"))

        staff = db.session.scalar(
            select(User)
            .where(
                User.id == staff_id,
                User.role == "staff",
            )
            .with_for_update()
        )

        if staff is None:
            db.session.rollback()
            abort(404)

        if staff.room_id != initial_room_id:
            db.session.rollback()

            flash(
                "Penempatan staff berubah selama proses berlangsung. "
                "Silakan ulangi penonaktifan.",
                "warning",
            )

            return redirect(url_for("admin.staffs"))

        if not staff.is_active:
            db.session.rollback()

            flash(
                "Akun staff tersebut sudah nonaktif.",
                "warning",
            )

            return redirect(url_for("admin.staffs"))

        staff_name = staff.full_name

        staff.is_active = False
        staff.room_id = None

        db.session.commit()

        flash(
            f"Akun staff {staff_name} berhasil dinonaktifkan. "
            "Ruangan sekarang tersedia untuk staff lain.",
            "success",
        )

    except IntegrityError:
        db.session.rollback()

        flash(
            "Gagal menonaktifkan akun staff. "
            "Silakan periksa kembali data terkait.",
            "danger",
        )

    return redirect(url_for("admin.staffs"))


# ==================================================
# MANAJEMEN STAFF - ACTIVATE
# ==================================================

@admin_bp.route(
    "/staff/<int:staff_id>/activate",
    methods=["GET", "POST"],
)
@role_required("admin")
def activate_staff(staff_id):
    staff = db.session.scalar(
        select(User)
        .where(
            User.id == staff_id,
            User.role == "staff",
        )
    )

    if staff is None:
        abort(404)

    if staff.is_active:
        flash("Akun staff tersebut sudah aktif.", "warning")
        return redirect(url_for("admin.staffs"))

    form = StaffActivationForm()

    if form.validate_on_submit():
        try:
            staff = db.session.scalar(
                select(User)
                .where(
                    User.id == staff_id,
                    User.role == "staff",
                )
                .with_for_update()
            )

            if staff is None:
                db.session.rollback()
                abort(404)

            if staff.is_active:
                db.session.rollback()
                flash(
                    "Akun staff tersebut sudah aktif.",
                    "warning",
                )
                return redirect(url_for("admin.staffs"))

            room = db.session.scalar(
                select(Room)
                .where(
                    Room.id == form.room_id.data,
                    Room.room_type == "OFFICE",
                    Room.is_active.is_(True),
                )
                .with_for_update()
            )

            if room is None:
                db.session.rollback()
                form.room_id.errors.append(
                    "Ruangan tidak ditemukan atau sudah tidak aktif."
                )

                return render_template(
                    "admin/staff/activate.html",
                    form=form,
                    staff=staff,
                )

            occupied_staff_id = db.session.scalar(
                select(User.id)
                .where(
                    User.role == "staff",
                    User.is_active.is_(True),
                    User.room_id == room.id,
                    User.id != staff.id,
                )
                .limit(1)
            )

            if occupied_staff_id is not None:
                db.session.rollback()
                form.room_id.errors.append(
                    "Ruangan tersebut sudah ditempati staff lain."
                )

                return render_template(
                    "admin/staff/activate.html",
                    form=form,
                    staff=staff,
                )

            staff.room_id = room.id
            staff.is_active = True

            db.session.commit()

            flash(
                f"Akun staff {staff.full_name} berhasil "
                f"diaktifkan kembali dan ditempatkan "
                f"di {room.room_name}.",
                "success",
            )

            return redirect(url_for("admin.staffs"))

        except IntegrityError:
            db.session.rollback()

            flash(
                "Aktivasi gagal. Ruangan mungkin sudah digunakan "
                "atau terjadi konflik data. Silakan coba kembali.",
                "danger",
            )

    return render_template(
        "admin/staff/activate.html",
        form=form,
        staff=staff,
    )

# ==================================================
# RIWAYAT TRANSAKSI - READ
# ==================================================

@admin_bp.route("/transactions")
@role_required("admin")
def transaction_history():
    allowed_types = {
        "RECEIPT",
        "DISTRIBUTION",
        "RETURN",
        "DISPOSAL",
    }

    conditions = []

    # Filter kategori transaksi.
    transaction_type = request.args.get(
        "type", "", type=str
    ).strip().upper()

    if transaction_type:
        if transaction_type in allowed_types:
            conditions.append(
                InventoryTransaction.transaction_type
                == transaction_type
            )
        else:
            transaction_type = ""
            flash(
                "Kategori transaksi tidak valid.",
                "warning",
            )

    # Pencarian kode transaksi.
    search_term = request.args.get(
        "q", "", type=str
    ).strip()[:80]

    if search_term:
        conditions.append(
            InventoryTransaction.transaction_code.ilike(
                f"%{search_term}%"
            )
        )

    # Filter tanggal awal.
    date_from = request.args.get(
        "date_from", "", type=str
    ).strip()

    if date_from:
        try:
            start_date = datetime.strptime(
                date_from, "%Y-%m-%d"
            )

            conditions.append(
                InventoryTransaction.transaction_date
                >= start_date
            )

        except ValueError:
            date_from = ""
            flash(
                "Format tanggal awal tidak valid.",
                "warning",
            )

    # Filter tanggal akhir.
    date_to = request.args.get(
        "date_to", "", type=str
    ).strip()

    if date_to:
        try:
            end_date = (
                datetime.strptime(date_to, "%Y-%m-%d")
                + timedelta(days=1)
            )

            conditions.append(
                InventoryTransaction.transaction_date
                < end_date
            )

        except ValueError:
            date_to = ""
            flash(
                "Format tanggal akhir tidak valid.",
                "warning",
            )

    # Pastikan rentang tanggal tidak terbalik.
    if date_from and date_to and date_from > date_to:
        flash(
        "Tanggal awal tidak boleh melebihi tanggal akhir.",
        "warning",
    )

        return redirect(url_for("admin.transaction_history"))

    # Pagination.
    try:
        page = max(
            1,
            int(request.args.get("page", 1)),
        )
    except (TypeError, ValueError):
        page = 1

    per_page = 20

    # Hitung total transaksi sesuai filter.
    total = db.session.scalar(
        select(func.count(InventoryTransaction.id))
        .where(*conditions)
    ) or 0

    total_pages = max(
        1,
        (total + per_page - 1) // per_page,
    )

    page = min(page, total_pages)

    # Ambil data transaksi beserta relasinya.
    stmt = (
        select(InventoryTransaction)
        .options(
            selectinload(InventoryTransaction.source_room),
            selectinload(InventoryTransaction.destination_room),
            selectinload(InventoryTransaction.performer),
        )
        .where(*conditions)
        .order_by(
            InventoryTransaction.transaction_date.desc(),
            InventoryTransaction.id.desc(),
        )
        .limit(per_page)
        .offset((page - 1) * per_page)
    )

    transactions = db.session.scalars(stmt).all()

    return render_template(
        "admin/transactions/index.html",
        transactions=transactions,
        page=page,
        per_page=per_page,
        total=total,
        total_pages=total_pages,
        transaction_type=transaction_type,
        search_term=search_term,
        date_from=date_from,
        date_to=date_to,
    )


# ==================================================
# RIWAYAT TRANSAKSI - PRINT
# ==================================================

@admin_bp.route("/transactions/print")
@role_required("admin")
def print_transaction_history():
    allowed_types = {
        "RECEIPT",
        "DISTRIBUTION",
        "RETURN",
        "DISPOSAL",
    }

    conditions = []

    # FILTER JENIS TRANSAKSI
    transaction_type = request.args.get(
        "type", "", type=str
    ).strip().upper()

    if transaction_type:
        if transaction_type in allowed_types:
            conditions.append(
                InventoryTransaction.transaction_type
                == transaction_type
            )
        else:
            flash(
                "Kategori transaksi tidak valid.",
                "warning",
            )
            return redirect(
                url_for("admin.transaction_history")
            )

    # PENCARIAN KODE TRANSAKSI
    search_term = request.args.get(
        "q", "", type=str
    ).strip()[:80]

    if search_term:
        conditions.append(
            InventoryTransaction.transaction_code.ilike(
                f"%{search_term}%"
            )
        )

    # FILTER TANGGAL AWAL
    date_from = request.args.get(
        "date_from", "", type=str
    ).strip()

    if date_from:
        try:
            start_date = datetime.strptime(
                date_from, "%Y-%m-%d"
            )

            conditions.append(
                InventoryTransaction.transaction_date
                >= start_date
            )

        except ValueError:
            flash(
                "Format tanggal awal tidak valid.",
                "warning",
            )
            return redirect(
                url_for("admin.transaction_history")
            )

    # FILTER TANGGAL AKHIR
    date_to = request.args.get(
        "date_to", "", type=str
    ).strip()

    if date_to:
        try:
            end_date = (
                datetime.strptime(date_to, "%Y-%m-%d")
                + timedelta(days=1)
            )

            conditions.append(
                InventoryTransaction.transaction_date
                < end_date
            )

        except ValueError:
            flash(
                "Format tanggal akhir tidak valid.",
                "warning",
            )
            return redirect(
                url_for("admin.transaction_history")
            )

    # VALIDASI RENTANG TANGGAL
    if date_from and date_to and date_from > date_to:
        flash(
            "Tanggal awal tidak boleh melebihi tanggal akhir.",
            "warning",
        )
        return redirect(
            url_for("admin.transaction_history")
        )

    # AMBIL SELURUH TRANSAKSI SESUAI FILTER
    # Tidak menggunakan limit dan offset pagination.
    stmt = (
        select(InventoryTransaction)
        .options(
            selectinload(
                InventoryTransaction.source_room
            ),
            selectinload(
                InventoryTransaction.destination_room
            ),
            selectinload(
                InventoryTransaction.performer
            ),
        )
        .where(*conditions)
        .order_by(
            InventoryTransaction.transaction_date.desc(),
            InventoryTransaction.id.desc(),
        )
    )

    transactions = db.session.scalars(stmt).all()

    return render_template(
        "admin/transactions/print.html",
        transactions=transactions,
        total=len(transactions),
        transaction_type=transaction_type,
        search_term=search_term,
        date_from=date_from,
        date_to=date_to,
        printed_at=datetime.now(),
    )


# ==================================================
# RIWAYAT TRANSAKSI - DETAIL
# ==================================================

@admin_bp.route("/transactions/<int:transaction_id>")
@role_required("admin")
def transaction_detail(transaction_id):

    stmt = (
        select(InventoryTransaction)
        .options(
            selectinload(InventoryTransaction.source_room),
            selectinload(InventoryTransaction.destination_room),
            selectinload(InventoryTransaction.performer),
            selectinload(
                InventoryTransaction.details
            )
            .selectinload(TransactionDetail.asset)
            .selectinload(Asset.item),
        )
        .where(
            InventoryTransaction.id == transaction_id
        )
    )

    transaction = db.session.scalar(stmt)

    if transaction is None:
        abort(404)

    return render_template(
        "admin/transactions/detail.html",
        transaction=transaction,
    )


# ==================================================
# RIWAYAT TRANSAKSI - PRINT DETAIL
# ==================================================

@admin_bp.route(
    "/transactions/<int:transaction_id>/print"
)
@role_required("admin")
def print_transaction_detail(transaction_id):

    stmt = (
        select(InventoryTransaction)
        .options(
            selectinload(InventoryTransaction.source_room),
            selectinload(InventoryTransaction.destination_room),
            selectinload(InventoryTransaction.performer),
            selectinload(
                InventoryTransaction.details
            )
            .selectinload(TransactionDetail.asset)
            .selectinload(Asset.item),
        )
        .where(
            InventoryTransaction.id == transaction_id
        )
    )

    transaction = db.session.scalar(stmt)

    if transaction is None:
        abort(404)

    return render_template(
        "admin/transactions/print_detail.html",
        transaction=transaction,
        printed_at=datetime.now(),
    )
