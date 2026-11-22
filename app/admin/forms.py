
from flask_wtf import FlaskForm
from wtforms import (
    StringField,
    TextAreaField,
    SubmitField,
    SelectField,
    PasswordField
)
from wtforms.validators import (
    DataRequired,
    Length,
    ValidationError,
    Optional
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

    def __init__(self, *args, staff=None, **kwargs):
        self.staff = staff
        super().__init__(*args, **kwargs)

        # ------------------------------------------
        # CARI RUANGAN YANG SUDAH DITEMPATI STAF
        # ------------------------------------------

        occupied_query = User.query.filter(
            User.role == "staff",
            User.room_id.isnot(None)
        )

        if self.staff is not None:
            occupied_query = occupied_query.filter(
                User.id != self.staff.id
            )

        # PERBAIKAN:
        # Unpacking tuple agar hasil berupa ID integer,
        # bukan tuple (room_id,).
        occupied_room_ids = {
            room_id
            for (room_id,) in occupied_query.with_entities(
                User.room_id
            ).all()
        }

        # ------------------------------------------
        # AMBIL RUANGAN YANG BISA DIPILIH
        # ------------------------------------------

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

        # Pertahankan ruangan milik akun yang sedang diedit.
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

        # ------------------------------------------
        # ATUR VALIDASI PASSWORD
        # ------------------------------------------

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

    # ------------------------------------------
    # VALIDASI NAMA LENGKAP
    # ------------------------------------------

    def validate_full_name(self, field):
        full_name = (field.data or "").strip()

        if not full_name:
            raise ValidationError("Nama lengkap wajib diisi.")

        field.data = full_name

    # ------------------------------------------
    # VALIDASI USERNAME
    # ------------------------------------------

    def validate_username(self, field):
        username = (field.data or "").strip()

        if not username:
            raise ValidationError("Username wajib diisi.")

        query = User.query.filter(
            db.func.lower(User.username) == username.lower()
        )

        if self.staff is not None:
            query = query.filter(User.id != self.staff.id)

        existing_user = query.first()

        if existing_user:
            raise ValidationError("Username sudah digunakan.")

        field.data = username

    # ------------------------------------------
    # VALIDASI RUANGAN
    # ------------------------------------------

    def validate_room_id(self, field):
        if field.data == 0:
            raise ValidationError("Silakan pilih ruangan.")

        room = db.session.get(Room, field.data)

        if room is None:
            raise ValidationError("Ruangan tidak ditemukan.")

        # Akun yang sedang diedit boleh tetap menggunakan ruangan lamanya.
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

    # ------------------------------------------
    # VALIDASI KONFIRMASI PASSWORD
    # ------------------------------------------

    def validate_confirm_password(self, field):
        password = self.password.data or ""
        confirmation = field.data or ""

        if password != confirmation:
            raise ValidationError(
                "Konfirmasi password tidak sesuai."
            )
