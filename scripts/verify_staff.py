
from sqlalchemy import text

from app import create_app
from app.extensions import db
from app.models import User

app = create_app()

with app.app_context():

    # Memeriksa database yang sedang digunakan
    database = db.session.execute(
        text("SELECT DATABASE()")
    ).scalar()

    print("=" * 45)
    print("PEMERIKSAAN DATABASE")
    print("=" * 45)

    print("Database aktif:", database)

    # Memeriksa seluruh akun
    users = User.query.with_entities(
        User.id,
        User.username,
        User.role,
        User.room_id
    ).all()

    print("\nDAFTAR PENGGUNA:")

    for user in users:
        print(
            f"ID: {user.id} | "
            f"Username: {user.username} | "
            f"Role: {user.role} | "
            f"Room: {user.room_id}"
        )

    print("\nTotal pengguna:", len(users))

    db.session.remove()
