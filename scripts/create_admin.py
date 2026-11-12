
from getpass import getpass

from app import create_app
from app.extensions import db
from app.models import User


app = create_app()

with app.app_context():

    print("=" * 45)
    print("PEMBUATAN AKUN ADMIN")
    print("=" * 45)

    full_name = input("Nama lengkap: ").strip()
    username = input("Username: ").strip()

    if not full_name or not username:
        print("Nama dan username wajib diisi.")
        raise SystemExit(1)

    existing_user = User.query.filter_by(
        username=username
    ).first()

    if existing_user:
        print("Username sudah digunakan.")
        raise SystemExit(1)

    password = getpass("Password: ")
    password_confirmation = getpass("Konfirmasi password: ")

    if len(password) < 12:
        print("Password minimal 12 karakter.")
        raise SystemExit(1)

    if password != password_confirmation:
        print("Konfirmasi password tidak cocok.")
        raise SystemExit(1)

    admin = User(
        full_name=full_name,
        username=username,
        role="admin",
        room_id=None,
        is_active=True
    )

    admin.set_password(password)

    try:
        db.session.add(admin)
        db.session.commit()

        print("\nAkun admin berhasil dibuat!")
        print(f"Username: {admin.username}")
        print(f"Role: {admin.role}")

    except Exception as error:
        db.session.rollback()
        print("\nGagal membuat akun admin.")
        print(error)

    finally:
        db.session.remove()
