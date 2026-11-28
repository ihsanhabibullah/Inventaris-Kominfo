
from flask_wtf import FlaskForm
from wtforms import (
    StringField,
    TextAreaField,
    SubmitField,
    SelectField,
    PasswordField,
    Form,
    FieldList,
    FormField,
    IntegerField,
    HiddenField,
    SelectMultipleField
)
from wtforms.validators import (
    DataRequired,
    Length,
    ValidationError,
    Optional,
    InputRequired,
    NumberRange
)

from app.extensions import db
from app.models import User, Room, Category, Item, Asset


# ==================================================
# FORM MANAJEMEN RUANGAN
# ==================================================

class RoomForm(FlaskForm):

    def __init__(self, *args, room=None, **kwargs):
        self.room = room
        super().__init__(*args, **kwargs)

    room_code = StringField(
        "Kode Ruangan",
        validators=[
            DataRequired(message="Kode ruangan wajib diisi."),
            Length(max=20, message="Kode ruangan maksimal 20 karakter.")
        ]
    )

    room_name = StringField(
        "Nama Ruangan",
        validators=[
            DataRequired(message="Nama ruangan wajib diisi."),
            Length(max=100, message="Nama ruangan maksimal 100 karakter.")
        ]
    )

    description = TextAreaField(
        "Deskripsi",
        validators=[
            Length(max=1000, message="Deskripsi maksimal 1000 karakter.")
        ]
    )

    submit = SubmitField("Simpan Ruangan")

    def validate_room_code(self, field):
        room_code = (field.data or "").strip().upper()

        query = Room.query.filter_by(room_code=room_code)

        if self.room is not None:
            query = query.filter(Room.id != self.room.id)

        existing_room = query.first()

        if existing_room:
            raise ValidationError("Kode ruangan sudah digunakan.")

        field.data = room_code

    def validate_room_name(self, field):
        field.data = (field.data or "").strip()

        if not field.data:
            raise ValidationError("Nama ruangan wajib diisi.")


# ==================================================
# FORM MANAJEMEN KATEGORI
# ==================================================

class CategoryForm(FlaskForm):

    def __init__(self, *args, category=None, **kwargs):
        self.category = category
        super().__init__(*args, **kwargs)

    category_name = StringField(
        "Nama Kategori",
        validators=[
            DataRequired(message="Nama kategori wajib diisi."),
            Length(max=100, message="Nama kategori maksimal 100 karakter.")
        ]
    )

    description = TextAreaField(
        "Deskripsi",
        validators=[
            Length(max=1000, message="Deskripsi maksimal 1000 karakter.")
        ]
    )

    submit = SubmitField("Simpan Kategori")

    def validate_category_name(self, field):
        category_name = (field.data or "").strip()

        if not category_name:
            raise ValidationError("Nama kategori wajib diisi.")

        query = Category.query.filter(
            db.func.lower(Category.category_name) == category_name.lower()
        )

        if self.category is not None:
            query = query.filter(Category.id != self.category.id)

        existing_category = query.first()

        if existing_category:
            raise ValidationError("Nama kategori sudah digunakan.")

        field.data = category_name


# ==================================================
# FORM MANAJEMEN BARANG (ITEM)
# ==================================================

class ItemForm(FlaskForm):

    def __init__(self, *args, item=None, **kwargs):
        self.item = item
        super().__init__(*args, **kwargs)

        categories = Category.query.order_by(
            Category.category_name.asc()
        ).all()

        self.category_id.choices = [
            (category.id, category.category_name)
            for category in categories
        ]

    item_code = StringField(
        "Kode Barang",
        validators=[
            DataRequired(message="Kode barang wajib diisi."),
            Length(max=30, message="Kode barang maksimal 30 karakter.")
        ]
    )

    item_name = StringField(
        "Nama Barang",
        validators=[
            DataRequired(message="Nama barang wajib diisi."),
            Length(max=150, message="Nama barang maksimal 150 karakter.")
        ]
    )

    category_id = SelectField(
        "Kategori",
        coerce=int,
        validators=[
            DataRequired(message="Kategori barang wajib dipilih.")
        ]
    )

    brand = StringField(
        "Merek",
        validators=[
            Length(max=100, message="Merek maksimal 100 karakter.")
        ]
    )

    model = StringField(
        "Model",
        validators=[
            Length(max=100, message="Model maksimal 100 karakter.")
        ]
    )

    description = TextAreaField("Deskripsi")

    submit = SubmitField("Simpan Barang")

    def validate_item_code(self, field):
        item_code = (field.data or "").strip().upper()

        if not item_code:
            raise ValidationError("Kode barang wajib diisi.")

        query = Item.query.filter(
            db.func.lower(Item.item_code) == item_code.lower()
        )

        if self.item is not None:
            query = query.filter(Item.id != self.item.id)

        existing_item = query.first()

        if existing_item:
            raise ValidationError("Kode barang sudah digunakan.")

        field.data = item_code

    def validate_item_name(self, field):
        item_name = (field.data or "").strip()

        if not item_name:
            raise ValidationError("Nama barang wajib diisi.")

        field.data = item_name

    def validate_category_id(self, field):
        if not field.data:
            raise ValidationError("Kategori barang wajib dipilih.")

        category = db.session.get(Category, field.data)

        if category is None:
            raise ValidationError("Kategori yang dipilih tidak ditemukan.")

    def validate_brand(self, field):
        field.data = (field.data or "").strip() or None

    def validate_model(self, field):
        field.data = (field.data or "").strip() or None

    def validate_description(self, field):
        field.data = (field.data or "").strip() or None


# ==================================================
# FORM MANAJEMEN ASET (ASSET)
# ==================================================

class AssetForm(FlaskForm):

    def __init__(self, *args, asset=None, **kwargs):
        self.asset = asset
        super().__init__(*args, **kwargs)

        active_items = (
            Item.query
            .filter_by(is_active=True)
            .order_by(Item.item_name.asc())
            .all()
        )

        self.item_id.choices = [
            (0, "-- Pilih Jenis Barang --")
        ] + [
            (item.id, item.item_name)
            for item in active_items
        ]

    inventory_number = StringField(
        "Nomor Inventaris",
        validators=[
            DataRequired(message="Nomor inventaris wajib diisi."),
            Length(max=50, message="Nomor inventaris maksimal 50 karakter.")
        ]
    )

    item_id = SelectField(
        "Jenis Barang",
        coerce=int,
        validators=[
            DataRequired(message="Jenis barang wajib dipilih.")
        ]
    )

    serial_number = StringField(
        "Nomor Seri",
        validators=[
            Length(max=100, message="Nomor seri maksimal 100 karakter.")
        ]
    )

    condition_status = SelectField(
        "Kondisi Aset",
        choices=[
            ("good", "Baik"),
            ("needs_repair", "Perlu Diperbaiki"),
            ("unusable", "Tidak Dapat Digunakan")
        ],
        validators=[
            DataRequired(message="Kondisi aset wajib dipilih.")
        ]
    )

    notes = TextAreaField(
        "Catatan",
        validators=[
            Length(max=1000, message="Catatan maksimal 1000 karakter.")
        ]
    )

    submit = SubmitField("Simpan Aset")

    def validate_inventory_number(self, field):
        inventory_number = (field.data or "").strip().upper()

        query = Asset.query.filter(
            db.func.lower(Asset.inventory_number) == inventory_number.lower()
        )

        if self.asset is not None:
            query = query.filter(Asset.id != self.asset.id)

        existing_asset = query.first()

        if existing_asset:
            raise ValidationError("Nomor inventaris sudah digunakan.")

        field.data = inventory_number

    def validate_item_id(self, field):
        if field.data == 0:
            raise ValidationError("Silakan pilih jenis barang.")

        item = Item.query.filter_by(
            id=field.data,
            is_active=True
        ).first()

        if item is None:
            raise ValidationError(
                "Jenis barang tidak ditemukan atau sudah tidak aktif."
            )

    def validate_serial_number(self, field):
        field.data = (field.data or "").strip() or None

    def validate_notes(self, field):
        field.data = (field.data or "").strip() or None


# ==================================================
# FORM MANAJEMEN AKUN STAF
# ==================================================

class StaffForm(FlaskForm):

    full_name = StringField(
        "Nama Lengkap",
        validators=[
            DataRequired(message="Nama lengkap wajib diisi."),
            Length(max=150, message="Nama lengkap maksimal 150 karakter.")
        ]
    )

    username = StringField(
        "Username",
        validators=[
            DataRequired(message="Username wajib diisi."),
            Length(max=50, message="Username maksimal 50 karakter.")
        ]
    )

    room_id = SelectField(
        "Ruangan",
        coerce=int,
        validators=[
            DataRequired(message="Ruangan wajib dipilih.")
        ]
    )

    password = PasswordField("Password")

    confirm_password = PasswordField("Konfirmasi Password")

    submit = SubmitField("Simpan Akun Staf")

    def __init__(self, *args, staff=None, **kwargs):
        self.staff = staff
        super().__init__(*args, **kwargs)

        # ==========================================
        # STAFF NONAKTIF
        # ==========================================

        if self.staff is not None and not self.staff.is_active:

            self.room_id.choices = [
                (0, "Tidak ada penempatan ruangan")
            ]

            self.room_id.validators = []

            if not self.is_submitted():
                self.room_id.data = 0

        # ==========================================
        # STAFF AKTIF / STAFF BARU
        # ==========================================

        else:

            occupied_query = User.query.filter(
                User.role == "staff",
                User.room_id.isnot(None)
            )

            if self.staff is not None:
                occupied_query = occupied_query.filter(
                    User.id != self.staff.id
                )

            occupied_room_ids = {
                room_id
                for (room_id,) in occupied_query.with_entities(
                    User.room_id
                ).all()
            }

            available_rooms = (
                Room.query
                .filter(
                    Room.room_type == "OFFICE",
                    Room.is_active.is_(True)
                )
                .order_by(Room.room_name.asc())
                .all()
            )

            self.room_id.choices = [
                (0, "-- Pilih Ruangan --")
            ]

            for room in available_rooms:
                if room.id not in occupied_room_ids:
                    self.room_id.choices.append(
                        (room.id, room.room_name)
                    )

            # Pertahankan ruangan staff yang sedang diedit.
            if (
                self.staff is not None
                and self.staff.room_id is not None
            ):
                current_room = db.session.get(
                    Room,
                    self.staff.room_id
                )

                if current_room is not None:
                    current_choice = (
                        current_room.id,
                        current_room.room_name
                    )

                    if current_choice not in self.room_id.choices:
                        self.room_id.choices.append(current_choice)

        # ==========================================
        # VALIDASI PASSWORD
        # ==========================================

        if self.staff is None:
            self.password.validators = [
                DataRequired(
                    message="Password wajib diisi."
                ),
                Length(
                    min=8,
                    max=128,
                    message="Password harus terdiri dari 8 sampai 128 karakter."
                )
            ]

        else:
            self.password.validators = [
                Optional(),
                Length(
                    min=8,
                    max=128,
                    message="Password harus terdiri dari 8 sampai 128 karakter."
                )
            ]

    # ==========================================
    # VALIDASI NAMA LENGKAP
    # ==========================================

    def validate_full_name(self, field):
        full_name = (field.data or "").strip()

        if not full_name:
            raise ValidationError(
                "Nama lengkap wajib diisi."
            )

        field.data = full_name

    # ==========================================
    # VALIDASI USERNAME
    # ==========================================

    def validate_username(self, field):
        username = (field.data or "").strip()

        if not username:
            raise ValidationError(
                "Username wajib diisi."
            )

        query = User.query.filter(
            db.func.lower(User.username) == username.lower()
        )

        if self.staff is not None:
            query = query.filter(
                User.id != self.staff.id
            )

        existing_user = query.first()

        if existing_user:
            raise ValidationError(
                "Username sudah digunakan."
            )

        field.data = username

    # ==========================================
    # VALIDASI RUANGAN
    # ==========================================

    def validate_room_id(self, field):

        if self.staff is not None and not self.staff.is_active:

            if field.data != 0:
                raise ValidationError(
                    "Staff nonaktif tidak boleh memiliki ruangan."
                )

            return

        if field.data == 0:
            raise ValidationError(
                "Silakan pilih ruangan."
            )

        room = db.session.get(
            Room,
            field.data
        )

        if room is None:
            raise ValidationError(
                "Ruangan tidak ditemukan."
            )

        if (
            self.staff is not None
            and self.staff.room_id == room.id
        ):
            return

        if (
            room.room_type != "OFFICE"
            or not room.is_active
        ):
            raise ValidationError(
                "Ruangan tidak aktif atau tidak dapat digunakan."
            )

        occupied = User.query.filter(
            User.role == "staff",
            User.room_id == room.id
        ).first()

        if occupied is not None:
            raise ValidationError(
                "Ruangan tersebut sudah ditempati staf lain."
            )

    # ==========================================
    # VALIDASI KONFIRMASI PASSWORD
    # ==========================================

    def validate_confirm_password(self, field):
        password = self.password.data or ""
        confirmation = field.data or ""

        if password != confirmation:
            raise ValidationError(
                "Konfirmasi password tidak sesuai."
            )



# ==================================================
# FORM AKTIVASI KEMBALI AKUN STAFF
# ==================================================

class StaffActivationForm(FlaskForm):

    room_id = SelectField(
        "Ruangan Penempatan",
        coerce=int,
        validators=[
            DataRequired(
                message="Ruangan wajib dipilih."
            )
        ]
    )

    submit = SubmitField("Aktifkan Akun Staff")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Ambil ruangan yang sudah ditempati staff aktif.
        occupied_room_ids = {
            room_id
            for (room_id,) in (
                db.session.query(User.room_id)
                .filter(
                    User.role == "staff",
                    User.is_active.is_(True),
                    User.room_id.isnot(None)
                )
                .all()
            )
        }

        # Ambil hanya ruangan OFFICE yang aktif.
        available_rooms = (
            Room.query
            .filter(
                Room.room_type == "OFFICE",
                Room.is_active.is_(True)
            )
            .order_by(Room.room_name.asc())
            .all()
        )

        self.room_id.choices = [
            (0, "-- Pilih Ruangan --")
        ]

        for room in available_rooms:
            if room.id not in occupied_room_ids:
                self.room_id.choices.append(
                    (room.id, room.room_name)
                )

    def validate_room_id(self, field):

        if field.data == 0:
            raise ValidationError(
                "Silakan pilih ruangan."
            )

        room = db.session.get(
            Room,
            field.data
        )

        if room is None:
            raise ValidationError(
                "Ruangan tidak ditemukan."
            )

        if (
            room.room_type != "OFFICE"
            or not room.is_active
        ):
            raise ValidationError(
                "Ruangan harus aktif dan bertipe OFFICE."
            )

        occupied_staff = db.session.scalar(
            db.select(User.id)
            .where(
                User.role == "staff",
                User.is_active.is_(True),
                User.room_id == room.id
            )
            .limit(1)
        )

        if occupied_staff is not None:
            raise ValidationError(
                "Ruangan tersebut sudah ditempati staff lain."
            )


# ==================================================
# FORM PEMERIKSAAN PERMINTAAN DISTRIBUSI ASET
# ==================================================

class DistributionReviewLineForm(Form):
    """
    Form untuk satu baris barang dalam permintaan.
    Menggunakan Form biasa agar tidak membuat CSRF token
    tambahan pada setiap baris.
    """

    detail_id = HiddenField(
        validators=[
            InputRequired(message="Identitas rincian barang tidak valid.")
        ]
    )

    approved_qty = IntegerField(
        "Jumlah Disetujui",
        validators=[
            InputRequired(
                message="Jumlah persetujuan wajib diisi."
            ),
            NumberRange(
                min=0,
                max=4294967295,
                message="Jumlah persetujuan tidak valid."
            )
        ],
        render_kw={
            "min": 0,
            "step": 1
        }
    )

    notes = TextAreaField(
        "Catatan Barang",
        validators=[
            Length(
                max=1000,
                message="Catatan maksimal 1000 karakter."
            )
        ]
    )


class AdminDistributionReviewForm(FlaskForm):
    """
    Form utama pemeriksaan permintaan distribusi aset.
    """

    items = FieldList(
        FormField(DistributionReviewLineForm),
        min_entries=1,
        max_entries=20
    )

    admin_notes = TextAreaField(
        "Catatan Admin",
        validators=[
            Optional(),
            Length(
                max=2000,
                message="Catatan admin maksimal 2000 karakter."
            )
        ]
    )

    submit = SubmitField("Simpan Keputusan")

    def validate_items(self, field):
        """
        Mencegah satu rincian barang dikirim lebih dari sekali.
        """

        submitted_ids = []

        for entry in field.entries:
            detail_id = entry.form.detail_id.data

            if not detail_id:
                continue

            if detail_id in submitted_ids:
                raise ValidationError(
                    "Rincian barang tidak boleh dikirim berulang."
                )

            submitted_ids.append(detail_id)


# ==================================================
# FORM PEMERIKSAAN PERMINTAAN PENGEMBALIAN ASET
# ==================================================

class ReturnReviewLineForm(Form):
    """
    Form untuk pemeriksaan satu aset dalam permintaan
    pengembalian.
    """

    detail_id = HiddenField(
        validators=[
            InputRequired(
                message="Identitas aset tidak valid."
            )
        ]
    )

    decision = SelectField(
        "Keputusan",
        choices=[
            ("", "-- Pilih Keputusan --"),
            ("RECEIVED", "Terima Pengembalian"),
            ("REJECTED", "Tolak Pengembalian"),
        ],
        validators=[
            DataRequired(
                message="Keputusan pemeriksaan wajib dipilih."
            )
        ],
    )

    received_condition = SelectField(
        "Kondisi Saat Diterima",
        choices=[
            ("", "-- Pilih Kondisi --"),
            ("good", "Baik"),
            ("needs_repair", "Perlu Diperbaiki"),
            ("unusable", "Tidak Dapat Digunakan"),
        ],
        validators=[
            Optional(),
        ],
    )

    admin_note = TextAreaField(
        "Catatan Admin",
        validators=[
            Optional(),
            Length(
                max=1000,
                message="Catatan maksimal 1000 karakter."
            ),
        ],
    )


class AdminReturnReviewForm(FlaskForm):
    """
    Form utama pemeriksaan permintaan pengembalian aset.
    """

    items = FieldList(
        FormField(ReturnReviewLineForm),
        min_entries=1,
        max_entries=20,
    )

    admin_notes = TextAreaField(
        "Catatan Pemeriksaan Admin",
        validators=[
            Optional(),
            Length(
                max=2000,
                message="Catatan admin maksimal 2000 karakter."
            ),
        ],
    )

    submit = SubmitField("Simpan Hasil Pemeriksaan")

    def validate_items(self, field):
        """
        Mencegah ID aset dikirim berulang.
        """

        submitted_ids = []

        for entry in field.entries:
            detail_id = (entry.form.detail_id.data or "").strip()

            if not detail_id:
                raise ValidationError(
                    "Identitas aset tidak valid."
                )

            if detail_id in submitted_ids:
                raise ValidationError(
                    "Aset tidak boleh dikirim berulang."
                )

            submitted_ids.append(detail_id)

            decision = entry.form.decision.data

            if decision not in ("RECEIVED", "REJECTED"):
                raise ValidationError(
                    "Keputusan pemeriksaan tidak valid."
                )

            received_condition = (
                entry.form.received_condition.data
            )

            if decision == "RECEIVED":
                if received_condition not in (
                    "good",
                    "needs_repair",
                    "unusable",
                ):
                    raise ValidationError(
                        "Kondisi aset wajib dipilih "
                        "untuk aset yang diterima."
                    )

            elif decision == "REJECTED":
                # Kondisi penerimaan tidak digunakan
                # untuk aset yang ditolak.
                entry.form.received_condition.data = None


class DistributionAssetSelectionForm(Form):
    detail_id = HiddenField(
        validators=[
            InputRequired(
                message="ID detail barang wajib tersedia."
            )
        ]
    )

    asset_ids = SelectMultipleField(
        "Pilih Nomor Inventaris",
        coerce=int
    )


# ==================================================
# FORM DISTRIBUSI MANUAL ASET
# ==================================================

class AdminDistributionForm(FlaskForm):
    """
    Form distribusi manual dengan kelompok pilihan aset
    yang terpisah untuk setiap detail barang.
    """

    items = FieldList(
        FormField(DistributionAssetSelectionForm),
        min_entries=0,
        max_entries=20
    )

    notes = TextAreaField(
        "Catatan Distribusi",
        validators=[
            Optional(),
            Length(
                max=2000,
                message="Catatan maksimal 2000 karakter."
            )
        ]
    )

    submit = SubmitField("Distribusikan Aset")

    def __init__(
        self,
        *args,
        request_items=None,
        warehouse_id=None,
        **kwargs
    ):
        super().__init__(*args, **kwargs)

        request_items = request_items or []

        details_by_id = {
            str(detail.id): detail
            for detail in request_items
            if detail.approved_qty > detail.fulfilled_qty
        }

        # Pada GET, buat satu entry untuk setiap detail yang
        # masih memiliki sisa kuantitas.
        # Pada POST, pertahankan entry yang berasal dari form
        # agar data kiriman tidak tertimpa atau digandakan.
        if not self.items.entries:
            for detail in request_items:
                remaining_qty = (
                    detail.approved_qty - detail.fulfilled_qty
                )

                if remaining_qty <= 0:
                    continue

                entry = self.items.append_entry()
                entry.form.detail_id.data = str(detail.id)

        # Isi pilihan aset berdasarkan detail_id pada setiap entry.
        # Pada POST, detail_id yang dikirim tetap akan diverifikasi
        # kembali oleh route sebelum transaksi disimpan.
        for entry in self.items:
            detail_id = str(entry.form.detail_id.data or "")
            detail = details_by_id.get(detail_id)

            if detail is None or warehouse_id is None:
                entry.form.asset_ids.choices = []
                continue

            eligible_assets = (
                Asset.query
                .filter(
                    Asset.item_id == detail.item_id,
                    Asset.room_id == warehouse_id,
                    Asset.asset_status == "ACTIVE",
                    Asset.condition_status == "good"
                )
                .order_by(Asset.inventory_number.asc())
                .all()
            )

            entry.form.asset_ids.choices = [
                (asset.id, asset.inventory_number)
                for asset in eligible_assets
            ]

    def validate_items(self, field):
        """
        Memastikan minimal satu aset dipilih dan tidak ada
        aset yang dipilih berulang pada kelompok berbeda.
        """

        selected_ids = []
        submitted_detail_ids = []

        for entry in field.entries:
            detail_id = (entry.form.detail_id.data or "").strip()

            if not detail_id:
                raise ValidationError(
                    "Identitas detail barang tidak valid."
                )

            if detail_id in submitted_detail_ids:
                raise ValidationError(
                    "Detail barang tidak boleh dikirim berulang."
                )

            submitted_detail_ids.append(detail_id)

            selected_ids.extend(
                entry.form.asset_ids.data or []
            )

        if not selected_ids:
            raise ValidationError(
                "Pilih minimal satu aset untuk didistribusikan."
            )

        if len(selected_ids) != len(set(selected_ids)):
            raise ValidationError(
                "Aset yang sama tidak boleh dipilih berulang."
            )
