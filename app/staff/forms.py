
from flask_wtf import FlaskForm
from wtforms import (
    Form,
    TextAreaField,
    SubmitField,
    SelectField,
    IntegerField,
    FieldList,
    FormField
)
from wtforms.validators import (
    DataRequired,
    Length,
    NumberRange,
    ValidationError
)

from app.extensions import db
from app.models import (
    Item,
    Asset,
    InventoryRequest,
    ReturnRequestItem
)


# ==================================================
# FORM DETAIL BARANG YANG DIMINTA
# ==================================================

class DistributionRequestItemForm(Form):

    item_id = SelectField(
        "Jenis Barang",
        coerce=int,
        choices=[],
        validators=[
            DataRequired(
                message="Jenis barang wajib dipilih."
            )
        ]
    )

    requested_qty = IntegerField(
        "Jumlah Permintaan",
        validators=[
            DataRequired(
                message="Jumlah barang wajib diisi."
            ),
            NumberRange(
                min=1,
                max=4294967295,
                message="Jumlah barang minimal 1."
            )
        ],
        render_kw={
            "min": 1,
            "step": 1
        }
    )


# ==================================================
# FORM PENGAJUAN PERMINTAAN ASET STAFF
# ==================================================

class StaffDistributionRequestForm(FlaskForm):

    reason = TextAreaField(
        "Alasan Permintaan",
        validators=[
            DataRequired(
                message="Alasan permintaan wajib diisi."
            ),
            Length(
                max=2000,
                message="Alasan permintaan maksimal 2000 karakter."
            )
        ]
    )

    items = FieldList(
        FormField(DistributionRequestItemForm),
        min_entries=1,
        max_entries=20
    )

    submit = SubmitField("Ajukan Permintaan")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Ambil hanya jenis barang yang masih aktif.
        active_items = (
            Item.query
            .filter(Item.is_active.is_(True))
            .order_by(Item.item_name.asc())
            .all()
        )

        item_choices = [
            (0, "-- Pilih Jenis Barang --")
        ] + [
            (item.id, item.item_name)
            for item in active_items
        ]

        # Terapkan pilihan ke setiap baris barang.
        for entry in self.items.entries:
            entry.form.item_id.choices = item_choices

    # ==========================================
    # VALIDASI DETAIL PERMINTAAN
    # ==========================================

    def validate_items(self, field):

        selected_item_ids = []

        for entry in field.entries:

            item_id = entry.form.item_id.data

            if not item_id:
                continue

            # Cegah jenis barang yang sama dimasukkan
            # lebih dari satu kali.
            if item_id in selected_item_ids:
                raise ValidationError(
                    "Jenis barang yang sama tidak boleh "
                    "dimasukkan lebih dari satu kali."
                )

            selected_item_ids.append(item_id)

        # Minimal harus ada satu jenis barang valid.
        if not selected_item_ids:
            raise ValidationError(
                "Tambahkan minimal satu jenis barang."
            )

        # Periksa kembali status barang di database.
        active_item_ids = {
            item_id
            for (item_id,) in (
                Item.query
                .with_entities(Item.id)
                .filter(
                    Item.id.in_(selected_item_ids),
                    Item.is_active.is_(True)
                )
                .all()
            )
        }

        if len(active_item_ids) != len(selected_item_ids):
            raise ValidationError(
                "Salah satu jenis barang tidak ditemukan "
                "atau sudah tidak aktif."
            )


# ==================================================
# FORM DETAIL ASET YANG AKAN DIKEMBALIKAN
# ==================================================

class ReturnRequestItemForm(Form):

    asset_id = SelectField(
        "Aset",
        coerce=int,
        choices=[],
        validators=[
            DataRequired(
                message="Pilih aset yang akan dikembalikan."
            )
        ]
    )

    reported_condition = SelectField(
        "Kondisi Barang",
        choices=[
            ("good", "Baik"),
            ("needs_repair", "Perlu Diperbaiki"),
            ("unusable", "Tidak Dapat Digunakan")
        ],
        validators=[
            DataRequired(
                message="Kondisi barang wajib dipilih."
            )
        ]
    )


# ==================================================
# FORM PENGAJUAN PENGEMBALIAN ASET STAFF
# ==================================================

class StaffReturnRequestForm(FlaskForm):

    reason = TextAreaField(
        "Alasan Pengembalian",
        validators=[
            DataRequired(
                message="Alasan pengembalian wajib diisi."
            ),
            Length(
                max=2000,
                message="Alasan pengembalian maksimal 2000 karakter."
            )
        ]
    )

    items = FieldList(
        FormField(ReturnRequestItemForm),
        min_entries=1,
        max_entries=20
    )

    submit = SubmitField("Ajukan Pengembalian")

    def __init__(self, room_id=None, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Tanpa room_id, jangan tampilkan pilihan aset.
        if room_id is None:
            return

        # Cari aset yang sedang memiliki permintaan
        # pengembalian dengan status masih pending.
        pending_asset_ids = (
            db.session.query(ReturnRequestItem.asset_id)
            .join(
                InventoryRequest,
                ReturnRequestItem.request_id == InventoryRequest.id
            )
            .filter(
                InventoryRequest.request_type == "RETURN",
                InventoryRequest.status == "PENDING"
            )
            .subquery()
        )

        # Ambil aset aktif milik ruangan staff.
        # Aset yang sedang dalam pengajuan pengembalian
        # tidak boleh dipilih kembali.
        available_assets = (
            Asset.query
            .filter(
                Asset.room_id == room_id,
                Asset.asset_status == "ACTIVE",
                ~Asset.id.in_(pending_asset_ids)
            )
            .order_by(Asset.inventory_number.asc())
            .all()
        )

        asset_choices = [
            (0, "-- Pilih Aset --")
        ] + [
            (
                asset.id,
                f"{asset.inventory_number} - "
                f"{asset.item.item_name}"
            )
            for asset in available_assets
        ]

        # Terapkan pilihan ke setiap baris aset.
        for entry in self.items.entries:
            entry.form.asset_id.choices = asset_choices

    # ==========================================
    # VALIDASI DETAIL PENGEMBALIAN
    # ==========================================

    def validate_items(self, field):

        selected_asset_ids = []

        for entry in field.entries:

            asset_id = entry.form.asset_id.data

            if not asset_id:
                continue

            # Cegah aset yang sama dipilih berulang.
            if asset_id in selected_asset_ids:
                raise ValidationError(
                    "Aset yang sama tidak boleh dipilih "
                    "lebih dari satu kali."
                )

            selected_asset_ids.append(asset_id)

        # Minimal satu aset harus dipilih.
        if not selected_asset_ids:
            raise ValidationError(
                "Pilih minimal satu aset untuk dikembalikan."
            )

        # Periksa kembali aset yang dipilih di database.
        # Aset harus aktif dan berada di ruangan staff.
        available_asset_ids = {
            asset_id
            for (asset_id,) in (
                Asset.query
                .with_entities(Asset.id)
                .filter(
                    Asset.id.in_(selected_asset_ids),
                    Asset.room_id == self._room_id,
                    Asset.asset_status == "ACTIVE",
                    ~Asset.id.in_(
                        db.session.query(ReturnRequestItem.asset_id)
                        .join(
                            InventoryRequest,
                            ReturnRequestItem.request_id
                            == InventoryRequest.id
                        )
                        .filter(
                            InventoryRequest.request_type == "RETURN",
                            InventoryRequest.status == "PENDING"
                        )
                    )
                )
                .all()
            )
        }

        if len(available_asset_ids) != len(selected_asset_ids):
            raise ValidationError(
                "Salah satu aset tidak tersedia, bukan milik "
                "ruangan Anda, atau sedang dalam pengajuan "
                "pengembalian lain."
            )

    def __init__(self, room_id=None, *args, **kwargs):
        self._room_id = room_id
        super().__init__(*args, **kwargs)

        if room_id is None:
            return

        pending_asset_ids = (
            db.session.query(ReturnRequestItem.asset_id)
            .join(
                InventoryRequest,
                ReturnRequestItem.request_id == InventoryRequest.id
            )
            .filter(
                InventoryRequest.request_type == "RETURN",
                InventoryRequest.status == "PENDING"
            )
            .subquery()
        )

        available_assets = (
            Asset.query
            .filter(
                Asset.room_id == room_id,
                Asset.asset_status == "ACTIVE",
                ~Asset.id.in_(pending_asset_ids)
            )
            .order_by(Asset.inventory_number.asc())
            .all()
        )

        asset_choices = [
            (0, "-- Pilih Aset --")
        ] + [
            (
                asset.id,
                f"{asset.inventory_number} - "
                f"{asset.item.item_name}"
            )
            for asset in available_assets
        ]

        for entry in self.items.entries:
            entry.form.asset_id.choices = asset_choices
