
from getpass import getpass

from sqlalchemy.exc import IntegrityError

from app import create_app
from app.extensions import db
from app.models import User, Room


app = create_app()

with app.app_context():

    print("=" * 45)
    print("PEMBUATAN AKUN STAFF")
    print("=" * 45)

    full_name = input("Nama lengkap staff: ").strip()
    username = input("Username: ").strip()
    room_code = input("Kode ruangan: ").strip()

    if not full_name or not username or not room_code:
        print("Semua data wajib diisi.")
        raise SystemExit(1)

    # Periksa username
    existing_user = User.query.filter_by(
        username=username
    ).first()

    if existing_user:
        print("Username sudah digunakan.")
        raise SystemExit(1)

    # Periksa ruangan
    room = Room.query.filter_by(
        room_code=room_code
    ).first()

    if not room:
        print("Ruangan tidak ditemukan.")
        raise SystemExit(1)

    if room.room_type != "OFFICE":
        print("Staff tidak boleh ditempatkan di gudang.")
        raise SystemExit(1)

    if not room.is_active:
        print("Ruangan sedang tidak aktif.")
        raise SystemExit(1)

    # Periksa penugasan staff
    assigned_user = User.query.filter_by(
        room_id=room.id
    ).first()

    if assigned_user:
        print("Ruangan sudah memiliki staff.")
        raise SystemExit(1)

    password = getpass("Password: ")
    confirmation = getpass("Konfirmasi password: ")

    if len(password) < 12:
        print("Password minimal 12 karakter.")
        raise SystemExit(1)

    if password != confirmation:
        print("Konfirmasi password tidak cocok.")
        raise SystemExit(1)

    staff = User(
        full_name=full_name,
        username=username,
        role="staff",
        room_id=room.id,
        is_active=True
    )

    staff.set_password(password)

    try:
        db.session.add(staff)
        db.session.commit()

        print("\nAkun staff berhasil dibuat!")
        print(f"Nama     : {staff.full_name}")
        print(f"Username : {staff.username}")
        print(f"Ruangan  : {room.room_name}")
        print(f"Room ID  : {staff.room_id}")

    except IntegrityError:
        db.session.rollback()
        print("Gagal: username atau ruangan mungkin sudah digunakan.")

    except Exception as error:
        db.session.rollback()
        print(f"Terjadi kesalahan: {error}")

    finally:
        db.session.remove()
