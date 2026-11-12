
from sqlalchemy.orm import configure_mappers

from app import create_app
from app.extensions import db
from app.models import (
    User,
    Room,
    Category,
    Item,
    Asset,
    InventoryRequest,
    DistributionRequestItem,
    ReturnRequestItem,
    InventoryTransaction,
    TransactionDetail,
    AuditLog,
)

app = create_app()

with app.app_context():
    try:
        configure_mappers()

        print("=" * 50)
        print("VALIDASI RELASI SQLALCHEMY")
        print("=" * 50)

        for table_name in db.metadata.tables:
            print(f"[OK] Model: {table_name}")

        print("\nSemua relasi SQLAlchemy berhasil dikonfigurasi.")

    except Exception as error:
        print("\n[ERROR] Validasi gagal!")
        print(error)
